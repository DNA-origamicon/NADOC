"""Live Corner Join preview/commit with native history and final atom checks."""

from fastapi import HTTPException
from pydantic import BaseModel

from backend.api import state, part_join_preview
from backend.core.cluster_join import join_preview_token
from backend.core.cluster_join_corner import propose_corner_join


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
        "End to side" if params.get("method") == "end_to_side" else "Corner-style T Join"
        if params.get("method") == "corner_t"
        else "Experimental Corner Join",
        params,
        "corner-join",
        scoped=False,
    )
    return history.design


def geometry_report(design, seam_ids, moving_ids, fixed_ids, *, added_crossover_ids=()):
    import numpy as np
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_validation import CLASH_NM
    from backend.core.corner_seam_clashes import find_clashes
    from backend.core.ring_piercing import piercing_report

    model = build_atomistic_model(design)
    points = np.array([[a.x, a.y, a.z] for a in model.atoms])
    clashes = find_clashes(
        points, np.isfinite(points).all(1), model.bonds, CLASH_NM, 100000
    )
    checked_links = seam_ids | set(added_crossover_ids)
    join_clashes = []
    for clash in clashes:
        a, b = (model.atoms[i] for i in clash["serials"])
        if (
            {a.crossover_id, b.crossover_id} & checked_links
            or (a.helix_id in moving_ids and b.helix_id in fixed_ids)
            or (b.helix_id in moving_ids and a.helix_id in fixed_ids)
        ):
            join_clashes.append(clash)
    piercing = piercing_report(design, model=model)
    from backend.core.corner_join_scope import zero_insert_bond_lengths

    bonds = zero_insert_bond_lengths(design, model, seam_ids)
    for i, j in model.bonds:
        a, b = model.atoms[i], model.atoms[j]
        if {a.crossover_id, b.crossover_id} & seam_ids and (
            a.crossover_id,
            a.extra_base_k,
        ) != (b.crossover_id, b.extra_base_k):
            bonds.append(float(np.linalg.norm(points[i] - points[j])))
    return dict(
        join_clashes=len(join_clashes),
        other_contacts=len(clashes) - len(join_clashes),
        ring_piercings=piercing["n_pierced"],
        max_seam_bond_nm=max(bonds, default=0),
        clash_threshold_nm=CLASH_NM,
    )


def preview_corner(body):
    from backend.api.routes_cluster_join import _guard

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    _guard(design, revision, body)
    try:
        token = join_preview_token(design, body)
        offsets = (
            [0, -1, 1, -2, 2, -3, 3, -4, 4] if body.method in ("corner_t", "end_to_side") else [None]
        )
        checks = None
        failures = []
        for offset in offsets:
            selected = (
                body.model_copy(update={"short_connection_offset_bp": offset})
                if offset is not None
                else body
            )
            try:
                candidate, report = propose(design, selected, identity_seed=token[:14])
                candidate = recorded_candidate(
                    design, candidate, parameters(selected, token[:14])
                )
                clusters = {
                    c.id: set(c.helix_ids) for c in candidate.cluster_transforms
                }
                checks = geometry_report(
                    candidate,
                    {b["id"] for b in report["bridges"]},
                    clusters[body.moving_cluster_id],
                    clusters[body.fixed_cluster_id],
                    added_crossover_ids=report.get("reinforcement_crossover_ids", ()),
                )
            except ValueError as exc:
                failures.append(str(exc))
                continue
            if (
                not checks["join_clashes"]
                and not checks["ring_piercings"]
                and checks["max_seam_bond_nm"] <= 0.2
            ):
                break
        if checks is None:
            raise ValueError(failures[0] if failures else "No valid T Join candidate.")
        report.update(token=token, preview_token=token)
        if body.method in ("corner_t", "end_to_side"):
            report["short_connection_offset_bp"] = selected.short_connection_offset_bp
        report["geometry"] = checks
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
            from backend.api.corner_preview_projection import project_corner_preview
            report["native_preview"] = project_corner_preview(candidate, include_straight=False)
        return report
    except ValueError as exc:
        return dict(
            valid=False,
            errors=[str(exc)],
            warnings=[],
            design_id=design.id,
            revision=revision,
        )


def apply_corner(body):
    from backend.api.routes_cluster_join import _guard
    from backend.api.crud import _design_response_with_geometry

    params = parameters(body, body.preview_token[:14] if body.preview_token else None)
    report = None

    def build(design):
        nonlocal report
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
            result, report = propose(
                design, selected, identity_seed=params["bridge_identity_seed"]
            )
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
    payload = _design_response_with_geometry(
        updated, validation, preserve_feature_log_id=entry.id
    )
    payload["join"] = report
    return payload
