"""Live Corner Join preview/commit with native history and final atom checks."""

from fastapi import HTTPException
from pydantic import BaseModel

from backend.api import state, part_join_preview
from backend.core.cluster_join import join_preview_token
from backend.core.cluster_join_corner import propose_corner_join
from backend.core.join_construction_cache import construction_cache


def propose(design, body, *, identity_seed):
    if body.method == "end_to_side":
        from backend.core.join_end_side import propose_end_side
        return propose_end_side(design, body, identity_seed=identity_seed)
    if body.method == "corner_t":
        from backend.core.cluster_join_t import propose_t_join

        return propose_t_join(design, body, identity_seed=identity_seed)
    return propose_corner_join(design, body, identity_seed=identity_seed)


from backend.core.cluster_reconcile import MutationReport


class CornerJoinSettings(BaseModel):
    pass


def parameters(body, seed):
    return {
        **body.model_dump(mode="json"),
        "bridge_identity_seed": seed,
        "flexible_choices": {},
        "_proof_version": 1,
    }


def recorded_candidate(source, candidate, params):
    from backend.api.generated_history import GeneratedHistory

    history = GeneratedHistory(source, CornerJoinSettings())
    history.record(
        source,
        candidate,
        "cluster-join",
        "Brace" if params.get("method") == "brace" else
        "Phase-Aware Join" if params.get("method") == "phase_join" else
        "End to side" if params.get("method") == "end_to_side" else "Corner-style T Join"
        if params.get("method") == "corner_t"
        else "Experimental Corner Join",
        params,
        "corner-join",
        scoped=False,
    )
    return history.design


def geometry_report(design, seam_ids, moving_ids, fixed_ids, *, added_crossover_ids=(), details=False, model=None):
    import numpy as np
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_validation import CLASH_NM
    from backend.core.corner_seam_clashes import find_clashes
    from backend.core.ring_piercing import piercing_report

    if model is None:
        model = build_atomistic_model(design)
    points = np.array([[a.x, a.y, a.z] for a in model.atoms])
    clashes = find_clashes(
        points, np.isfinite(points).all(1), model.bonds, CLASH_NM, 100000
    )
    checked_links = seam_ids | set(added_crossover_ids)
    join_clashes = []
    conflicts, conflict_helices = set(), set()
    def identify(serials):
        atoms = [model.atoms[i] for i in serials]
        links = {a.crossover_id for a in atoms if a.crossover_id} & checked_links
        conflicts.update(links)
        if not links:
            conflict_helices.update(a.helix_id for a in atoms if a.helix_id)
    for clash in clashes:
        a, b = (model.atoms[i] for i in clash["serials"])
        if (
            {a.crossover_id, b.crossover_id} & checked_links
            or (a.helix_id in moving_ids and b.helix_id in fixed_ids)
            or (b.helix_id in moving_ids and a.helix_id in fixed_ids)
        ):
            join_clashes.append(clash)
            if details:
                identify(clash['serials'])
    piercing = piercing_report(design, model=model)
    if details:
        for hit in piercing['pierced']:
            identify([*hit['bond_serials'], *hit['ring_serials']])
    from backend.core.corner_join_scope import zero_insert_bond_lengths

    bonds = zero_insert_bond_lengths(design, model, seam_ids)
    for i, j in model.bonds:
        a, b = model.atoms[i], model.atoms[j]
        if {a.crossover_id, b.crossover_id} & seam_ids and (
            a.crossover_id,
            a.extra_base_k,
        ) != (b.crossover_id, b.extra_base_k):
            length = float(np.linalg.norm(points[i] - points[j]))
            bonds.append(length)
            if details and length > .2:
                identify((i, j))
    checks = dict(
        join_clashes=len(join_clashes),
        other_contacts=len(clashes) - len(join_clashes),
        ring_piercings=piercing["n_pierced"],
        max_seam_bond_nm=max(bonds, default=0),
        clash_threshold_nm=CLASH_NM,
    )
    if details:
        checks.update(conflict_link_ids=sorted(conflicts), conflict_helix_ids=sorted(conflict_helices))
    if not checks['join_clashes'] and not checks['ring_piercings'] and checks['max_seam_bond_nm'] <= 0.2:
        from backend.core.corner_seam_projection import remember_native_projection
        remember_native_projection(design, model)
    return checks


@construction_cache()
def preview_corner(body):
    from backend.api.routes_cluster_join import _guard

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    _guard(design, revision, body)
    search = None
    try:
        token = join_preview_token(design, body)
        if body.method == 'end_to_side':
            from backend.api.join_preview_geometry import solved_preview
            ready = solved_preview(token, design.id, revision)
            if ready is not None:
                return ready
        offsets = (
            [0, -1, 1, -2, 2, -3, 3, -4, 4] if body.method in ("corner_t", "end_to_side") else [None]
        )
        checks = None
        library = None
        evaluated = None
        failures = []
        last_failure = None
        search = None
        if getattr(body, 'algorithm_version', 0) >= 5:
            from backend.core.join_candidate_search import CornerCandidateSearch
            search = CornerCandidateSearch(body)
        requests = search if search is not None else (
                body.model_copy(update={"short_connection_offset_bp": offset})
                if offset is not None
                else body
                for offset in offsets)
        for selected in requests:
            try:
                native_candidate, report = propose(design, selected, identity_seed=token[:14])
                candidate = recorded_candidate(
                    design, native_candidate, parameters(selected, token[:14])
                )
                clusters = {
                    c.id: set(c.helix_ids) for c in candidate.cluster_transforms
                }
                if body.method == 'end_to_side':
                    # Canonical construction offsets remain part of the native
                    # command. Approximate atomic-template transfer is not the
                    # approved Join placement, and exact lookup adds a worker
                    # round trip without covering these endpoint conventions.
                    library = dict(status='native', lookup_attempted=False,
                                   construction='canonical-offsets' if body.algorithm_version >= 4 else 'native',
                                   placement='native')
                checks = geometry_report(
                    candidate,
                    {b["id"] for b in report["bridges"]},
                    clusters[body.moving_cluster_id],
                    clusters[body.fixed_cluster_id],
                    added_crossover_ids=report.get("reinforcement_crossover_ids", ()),
                    **({'details': True} if search is not None else {}),
                )
                if search is None:
                    evaluated = selected, native_candidate, candidate, report, checks, library
                else:
                    from backend.core.join_candidate_search import geometry_score
                    if evaluated is None or geometry_score(checks) < geometry_score(evaluated[4]):
                        evaluated = selected, native_candidate, candidate, report, checks, library
                if search is not None:
                    search.observe(report, checks)
            except ValueError as exc:
                from backend.core.join_failures import JoinConstructionFailure
                last_failure = exc
                if search is not None:
                    search.reject(exc)
                    failures.append(str(exc))
                    continue
                if isinstance(exc, JoinConstructionFailure):
                    raise  # Short-link offsets cannot fix angle or corner-cut failures.
                failures.append(str(exc))
                continue
            if (
                not checks["join_clashes"]
                and not checks["ring_piercings"]
                and checks["max_seam_bond_nm"] <= 0.2
            ):
                break
            if search is None and body.method in ("corner_t", "end_to_side") and not any(
                bridge.get("role") == "short" for bridge in report["bridges"]
            ):
                # Full-depth joins have no short links. Varying their offset
                # reproduces the same failed corner geometry on every attempt.
                break
        if evaluated is None:
            raise last_failure or ValueError("No valid T Join candidate.")
        # Later construction failures must not relabel a prior geometry verdict
        # with a different short offset or a partially constructed report.
        selected, native_candidate, candidate, report, checks, library = evaluated
        report.update(token=token, preview_token=token)
        if body.method in ("corner_t", "end_to_side"):
            report["short_connection_offset_bp"] = selected.short_connection_offset_bp
        report["geometry"] = checks
        if search is not None:
            report['construction_search'] = search.report()
            report['corner_candidate_indices'] = dict(selected.corner_candidate_indices)
            report['seam_insert_counts'] = dict(selected.seam_insert_counts)
        if (
            checks["join_clashes"]
            or checks["ring_piercings"]
            or checks["max_seam_bond_nm"] > 0.2
        ):
            report.update(
                valid=False,
                errors=[
                    "Final Corner geometry fails the clash, piercing or covalent-bond screen."
                ],
            )
        else:
            if checks["other_contacts"]:
                report["warnings"].append(
                    f"{checks['other_contacts']} other native contacts remain outside the join."
                )
            part_join_preview.remember(
                token,
                design.id,
                revision,
                {
                    "corner_geometry": checks,
                    **({'corner_candidate_indices': dict(selected.corner_candidate_indices)} if search is not None else {}),
                    **({'seam_insert_counts': dict(selected.seam_insert_counts)} if search is not None else {}),
                    **(
                        {
                            "short_connection_offset_bp": selected.short_connection_offset_bp
                        }
                        if body.method in ("corner_t", "end_to_side")
                        else {}
                    ),
                },
            )
        if body.method == "end_to_side" and report["valid"]:
            from backend.api.join_preview_geometry import component, remember
            report['corner_library'] = library
            native_report = dict(report)
            report['native_preview'] = component(candidate, library)
            report['prepared_geometry'] = remember(token, design.id, revision, candidate, report['native_preview'],
                native_result=native_candidate, report=native_report)
        return report
    except ValueError as exc:
        from backend.core.join_failures import JoinConstructionFailure
        return dict(
            valid=False,
            errors=[str(exc)],
            warnings=[],
            design_id=design.id,
            revision=revision,
            **({'failure': exc.report()} if isinstance(exc, JoinConstructionFailure) else {}),
            **({'construction_search': search.report()} if search is not None else {}),
        )


def apply_corner(body):
    from backend.api.routes_cluster_join import _guard
    from backend.api.crud import _design_response_with_geometry

    params = parameters(body, body.preview_token[:14] if body.preview_token else None)
    report = None
    prepared_geometry = None

    def build(design):
        nonlocal report, prepared_geometry
        _guard(design, body.expected_revision, body)
        if not body.preview_token or body.preview_token != join_preview_token(
            design, body
        ):
            raise HTTPException(
                409, detail="Join preview is stale or missing; preview again."
            )
        checked = part_join_preview.resolve(
            body.preview_token, design.id, body.expected_revision
        )
        if "corner_geometry" not in checked:
            raise HTTPException(
                409, detail="A checked Corner Join preview is required."
            )
        try:
            selected = body
            if body.method in ("corner_t", "end_to_side"):
                params["short_connection_offset_bp"] = checked[
                    "short_connection_offset_bp"
                ]
                selected = body.model_copy(
                    update={
                        "short_connection_offset_bp": checked[
                            "short_connection_offset_bp"
                        ]
                    }
                )
            if getattr(body, 'algorithm_version', 0) >= 5:
                choices = checked['corner_candidate_indices']
                params['corner_candidate_indices'] = choices
                selected = selected.model_copy(update={'corner_candidate_indices': choices})
                counts = checked['seam_insert_counts']
                params['seam_insert_counts'] = counts
                selected = selected.model_copy(update={'seam_insert_counts': counts})
            ready = None
            if body.method == 'end_to_side':
                from backend.api.join_preview_geometry import prepared
                ready = prepared(body.preview_token, design.id, body.expected_revision)
            if ready is not None:
                result, report, prepared_geometry = ready
            else:
                result, report = propose(design, selected, identity_seed=params["bridge_identity_seed"])
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        report["geometry"] = checked["corner_geometry"]
        return result, MutationReport()

    updated, validation, entry = state.mutate_with_feature_log(
        op_kind="cluster-join",
        label="End to side" if body.method == "end_to_side" else "Corner-style T Join"
        if body.method in ("corner_t", "end_to_side")
        else "Experimental Corner Join",
        params=params,
        fn=build,
        expected_revision=body.expected_revision,
    )
    if prepared_geometry is not None:
        from backend.api.crud import _design_response
        from backend.api.doc_context import should_skip_geometry
        payload = _design_response(updated, validation, preserve_feature_log_id=entry.id)
        if not should_skip_geometry():
            payload.update({key: prepared_geometry[key] for key in ('nucleotides', 'helix_axes',
                'straight_positions_by_helix', 'straight_helix_axes')})
        report['reused_preview_geometry'] = True
        report['corner_library'] = prepared_geometry['corner_library']
    else:
        payload = _design_response_with_geometry(updated, validation, preserve_feature_log_id=entry.id)
        report['reused_preview_geometry'] = False
    from backend.api.join_preview_geometry import forget
    forget(body.preview_token)
    payload["join"] = report
    return payload
