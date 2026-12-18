"""Atomic native cluster attachment previews and directed scaffold joins."""

from fastapi import APIRouter, HTTPException
from backend.api import state, part_join_history
from backend.core.cluster_join import (
    ClusterJoinRequest,
    cluster_join_candidates,
    propose_cluster_join,
    join_preview_token,
)
from backend.core.cluster_join_free import (
    FreeClusterJoinRequest,
    propose_free_cluster_join,
)
from backend.core.cluster_reconcile import MutationReport

from backend.core.cluster_join_corner import CornerJoinRequest
from backend.core.cluster_join_t import TCornerJoinRequest

from backend.core.join_end_side import EndSideJoinRequest
from backend.core.phase_join import PhaseJoinRequest
from backend.core.brace import BraceRequest, brace_faces

router = APIRouter()


def _current_end_side(body):
    if isinstance(body, EndSideJoinRequest) and body.algorithm_version < 3:
        raise HTTPException(
            422,
            detail="Choose End to side algorithm version 3 to preserve all outer cross-sections.",
        )


def _guard(design, revision, body):
    if design.id != body.expected_design_id:
        raise HTTPException(
            409, detail="Active design changed; select attachment sites again."
        )
    if revision != body.expected_revision:
        raise HTTPException(409, detail="Design changed; preview the join again.")


@router.get("/design/cluster-join/candidates")
def candidates(cluster_id: str | None = None):
    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    return {**cluster_join_candidates(design, cluster_id), "revision": revision}


@router.post("/design/cluster-join/preview")
def preview(
    body: BraceRequest
    | PhaseJoinRequest
    | EndSideJoinRequest
    | TCornerJoinRequest
    | CornerJoinRequest
    | ClusterJoinRequest
    | FreeClusterJoinRequest,
):
    if isinstance(body, PhaseJoinRequest):
        from backend.api import part_phase_join
        return part_phase_join.preview(body)
    if isinstance(body, BraceRequest):
        from backend.api import part_brace
        return part_brace.preview(body)
    _current_end_side(body)
    if isinstance(body, (CornerJoinRequest, TCornerJoinRequest)):
        from backend.api.part_corner_join_commands import preview_corner

        return preview_corner(body)
    from backend.api import part_join_preview
    from backend.core.part_flexible_choices import capture_flexible_choices

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    _guard(design, revision, body)
    from backend.core.join_terminal_ports import with_bevel_faces

    body = with_bevel_faces(design, body)
    try:
        identity_seed = join_preview_token(design, body)[:14]
        candidate, report = (
            propose_free_cluster_join
            if isinstance(body, FreeClusterJoinRequest)
            else propose_cluster_join
        )(design, body, identity_seed=identity_seed)
        part_join_preview.remember(
            report["token"], design.id, revision, capture_flexible_choices(candidate)
        )
        return report
    except ValueError as exc:
        return dict(
            valid=False,
            errors=[str(exc)],
            warnings=[],
            design_id=design.id,
            revision=revision,
        )


@router.post("/design/cluster-join/apply")
def apply(
    body: BraceRequest
    | PhaseJoinRequest
    | EndSideJoinRequest
    | TCornerJoinRequest
    | CornerJoinRequest
    | ClusterJoinRequest
    | FreeClusterJoinRequest,
):
    if isinstance(body, PhaseJoinRequest):
        from backend.api import part_phase_join
        return part_phase_join.apply(body)
    if isinstance(body, BraceRequest):
        from backend.api import part_brace
        return part_brace.apply(body)
    _current_end_side(body)
    if isinstance(body, (CornerJoinRequest, TCornerJoinRequest)):
        from backend.api.part_corner_join_commands import apply_corner

        return apply_corner(body)
    from backend.api.crud import _design_response_with_geometry
    from backend.api import part_join_preview
    from backend.core.part_flexible_choices import apply_flexible_choices

    from backend.core.join_terminal_ports import with_bevel_faces

    body = with_bevel_faces(state.get_or_404(), body)
    report = None
    identity_seed = body.preview_token[:14] if body.preview_token else None
    params = {**body.model_dump(mode="json"), "bridge_identity_seed": identity_seed}

    def build(design):
        nonlocal report
        _guard(design, body.expected_revision, body)
        if not body.preview_token or body.preview_token != join_preview_token(
            design, body
        ):
            raise HTTPException(
                409, detail="Join preview is stale or missing; preview again."
            )
        try:
            choices = part_join_preview.resolve(
                body.preview_token, design.id, body.expected_revision
            )
            params["flexible_choices"] = choices
            result, report = (
                propose_free_cluster_join
                if isinstance(body, FreeClusterJoinRequest)
                else propose_cluster_join
            )(design, body, identity_seed=identity_seed)
            result = apply_flexible_choices(result, choices)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        return result, MutationReport(
            new_helix_origins={
                b["helix_id"]: None
                for b in report["bridges"]
                if "helix_id" in b and not b.get("seam")
            }
        )

    updated, validation, entry = state.mutate_with_feature_log(
        op_kind="cluster-join",
        label="Attachment-Site Join",
        params=params,
        fn=build,
        expected_revision=body.expected_revision,
    )
    payload = _design_response_with_geometry(
        updated, validation, preserve_feature_log_id=entry.id
    )
    payload["join"] = report
    return payload


@router.get("/design/cluster-join/faces")
def faces():
    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    from backend.core.phase_join_curve import add_faces
    return {**add_faces(design, brace_faces(design)), "revision": revision,
            "phase_join": design.lattice_type.value in ("SQUARE", "HONEYCOMB")}


@router.post("/design/cluster-join/placement")
def placement(body: EndSideJoinRequest):
    from backend.core.join_end_side import place_end_side

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    _guard(design, revision, body)
    try:
        posed, report = place_end_side(design, body)
        from backend.api.corner_preview_projection import project_corner_preview

        report["native_preview"] = project_corner_preview(posed, include_straight=False)
        return report
    except ValueError as exc:
        return dict(
            valid=False, errors=[str(exc)], design_id=design.id, revision=revision
        )


@router.post("/design/cluster-join/arrangements")
def arrangements(body: EndSideJoinRequest):
    _current_end_side(body)
    from backend.core.join_end_side import end_side_arrangements

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    _guard(design, revision, body)
    try:
        return end_side_arrangements(design, body)
    except ValueError as exc:
        return dict(
            valid=False,
            errors=[str(exc)],
            arrangements=[],
            design_id=design.id,
            revision=revision,
        )

@router.get("/design/cluster-join/history/{feature_id}")
def edit_context(feature_id: str):
    return part_join_history.context(feature_id)


@router.post("/design/cluster-join/history/{feature_id}/preview")
def edit_preview(feature_id: str, body: part_join_history.JoinEdit):
    return part_join_history.preview(feature_id, body)


@router.patch("/design/cluster-join/history/{feature_id}")
def edit_apply(feature_id: str, body: part_join_history.JoinEdit):
    return part_join_history.apply(feature_id, body)
