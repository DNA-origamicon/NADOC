"""Preview a replacement Join on its original inputs and replay the remaining recipe."""

from fastapi import HTTPException
from backend.api import corner_prepared, part_phase_join, state
from backend.api.part_history_navigation import replay_prefix
from backend.api.part_recipe_edit import prepare_change, supports_recipe_edit
from backend.core.cluster_join import (
    ClusterJoinRequest,
    cluster_join_candidates,
    propose_cluster_join,
)
from backend.core.cluster_join_free import (
    FreeClusterJoinRequest,
    propose_free_cluster_join,
)
from backend.core.phase_join import PhaseJoinRequest, registration
from backend.core.phase_join_search import search

JoinEdit = PhaseJoinRequest | ClusterJoinRequest | FreeClusterJoinRequest


def _target(source, feature_id):
    for index, entry in enumerate(source.feature_log):
        if entry.id != feature_id:
            continue
        if getattr(entry, "op_kind", None) != "cluster-join" or entry.suppressed:
            break
        p = entry.params
        if p.get("_generator") or not supports_recipe_edit(source, entry):
            break
        if p.get("method") == "phase_join":
            return index, entry, PhaseJoinRequest
        if "first" in p and "second" in p:
            return index, entry, ClusterJoinRequest
        if p.get("mode") == "free":
            return index, entry, FreeClusterJoinRequest
        break
    raise HTTPException(
        409, detail="Select an active native Join in a complete part history."
    )


def context(feature_id):
    from backend.core.deformation import deformed_helix_axes
    from backend.core.join_end_side import face_catalog

    source, revision = state.copy_for_persist()
    if source is None:
        raise HTTPException(404, detail="No active design.")
    index, entry, schema = _target(source, feature_id)
    prefix = replay_prefix(source, source.feature_log[:index])
    phase = schema is PhaseJoinRequest
    return dict(
        feature_id=feature_id,
        design_id=source.id,
        revision=revision,
        inputs={
            k: v
            for k, v in entry.params.items()
            if k in schema.model_fields
            and k
            not in {
                "expected_design_id",
                "expected_revision",
                "preview_token",
                "bevel_faces",
                "drag_preview",
            }
        },
        sites=cluster_join_candidates(prefix) if not phase else {},
        faces=face_catalog(prefix) if phase else {},
        axes=deformed_helix_axes(prefix) if not phase else {},
        helices=[h.model_dump(mode="json") for h in prefix.helices]
        if not phase
        else [],
    )


def _fit(prefix, body, seed):
    if isinstance(body, PhaseJoinRequest):
        base = registration(prefix, body)
        plan, transfers, result, report = search(prefix, body, seed, base)
        choices = part_phase_join.recorded_choices(base, plan, transfers, result)
        return part_phase_join._params(body, seed, choices), report
    from backend.core.join_terminal_ports import with_bevel_faces
    from backend.core.part_flexible_choices import capture_flexible_choices

    body = with_bevel_faces(prefix, body)
    propose = (
        propose_free_cluster_join
        if isinstance(body, FreeClusterJoinRequest)
        else propose_cluster_join
    )
    result, report = propose(prefix, body, identity_seed=seed)
    return dict(
        body.model_dump(mode="json", exclude={"preview_token"}),
        _proof_version=1,
        bridge_identity_seed=seed,
        flexible_choices=capture_flexible_choices(result),
    ), report


def preview(feature_id, body):
    from backend.api.phase_miter_preview import _component
    from backend.core.part_history_proof import ProofBudgetExceeded
    from backend.core.phase_join_sections import DirectionConflict

    source, owner = corner_prepared.capture(body)
    index, entry, schema = _target(source, feature_id)
    if isinstance(body, PhaseJoinRequest) != (schema is PhaseJoinRequest):
        raise HTTPException(409, detail="Reopen the recorded Join method.")
    report = {}

    def bind(kind, params, prefix):
        # Replace the *entire* command. Old retry flags, cuts and torsions must
        # not leak into a different depth, phase, or full-depth interface.
        replacement, info = _fit(prefix, body, entry.params["bridge_identity_seed"])
        report.update(info)
        return replacement

    base = dict(design_id=source.id, revision=owner.revision)
    try:
        if isinstance(body, PhaseJoinRequest) and body.drag_preview:
            prefix = replay_prefix(source, source.feature_log[:index])
            _, _, _, paths = search(prefix, body, None, registration(prefix, body))
            return dict(
                **base, valid=True, provisional=True, preview_token=None, **paths
            )
        candidate, validation = prepare_change(
            source, source, index, lambda: None, params={}, input_binder=bind
        )
        edited = candidate.feature_log[index]
        if isinstance(body, PhaseJoinRequest) and entry.label == part_phase_join.label(
            entry.params
        ):
            candidate.feature_log[index] = edited.model_copy(
                update={"label": part_phase_join.label(edited.params)}
            )
        packet = _component(candidate)
        if isinstance(body, PhaseJoinRequest):
            stem_ids = {
                h
                for c in candidate.cluster_transforms
                if c.id == body.moving_cluster_id
                for h in c.helix_ids
            }
            part_phase_join.regions(packet, candidate, stem_ids)
        report.pop("token", None)
        report.pop("preview_token", None)
        token = corner_prepared.retain(
            owner,
            body,
            feature_id,
            candidate,
            {"feature_id": feature_id, "_validation": validation},
            assignment="join",
        )
        return dict(
            report,
            **base,
            valid=True,
            token=token,
            preview_token=token,
            native_preview=packet,
        )
    except ProofBudgetExceeded as exc:
        raise HTTPException(413, detail=str(exc)) from exc
    except ValueError as exc:
        return dict(
            **base,
            valid=False,
            errors=[str(exc)],
            warnings=[],
            compatibility=exc.compatibility
            if isinstance(exc, DirectionConflict)
            else None,
        )


def apply(feature_id, body):
    from backend.api.crud import _design_response_with_geometry

    if getattr(body, "drag_preview", False) or not body.preview_token:
        raise HTTPException(409, detail="Preview the updated Join before applying.")
    updated, packet, _, _ = corner_prepared.consume(body, feature_id, assignment="join")
    report = packet["_validation"]
    response = _design_response_with_geometry(
        updated,
        report,
        full_feature_log=True,
        normalize_legacy=False,
        compact_deformed=True,
    )
    removed = getattr(report, "auto_removed_features", [])
    if removed:
        response["removed_features"] = removed
        response["placement_warnings"] = [
            "Removed unoccupied routing features "
            + ", ".join(r["label"] for r in removed)
        ]
    return response
