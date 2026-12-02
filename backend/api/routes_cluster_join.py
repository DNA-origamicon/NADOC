"""Atomic native cluster attachment previews and directed scaffold joins."""

from fastapi import APIRouter, HTTPException
from backend.api import state
from backend.core.cluster_join import (
    ClusterJoinRequest,
    cluster_join_candidates,
    propose_cluster_join,
    join_preview_token,
)
from backend.core.cluster_join_free import FreeClusterJoinRequest, propose_free_cluster_join
from backend.core.cluster_reconcile import MutationReport

from backend.core.cluster_join_corner import CornerJoinRequest

router = APIRouter()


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
def preview(body: CornerJoinRequest | ClusterJoinRequest | FreeClusterJoinRequest):
    if isinstance(body, CornerJoinRequest):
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
        candidate, report = (propose_free_cluster_join if isinstance(body, FreeClusterJoinRequest) else propose_cluster_join)(design, body, identity_seed=identity_seed)
        part_join_preview.remember(report["token"], design.id, revision,
                                   capture_flexible_choices(candidate))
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
def apply(body: CornerJoinRequest | ClusterJoinRequest | FreeClusterJoinRequest):
    if isinstance(body, CornerJoinRequest):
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
            choices = part_join_preview.resolve(body.preview_token, design.id, body.expected_revision)
            params["flexible_choices"] = choices
            result, report = (propose_free_cluster_join if isinstance(body, FreeClusterJoinRequest) else propose_cluster_join)(design, body, identity_seed=identity_seed)
            result = apply_flexible_choices(result, choices)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        return result, MutationReport(
            new_helix_origins={b["helix_id"]: None for b in report["bridges"] if "helix_id" in b and not b.get("seam")}
        )

    updated, validation, entry = state.mutate_with_feature_log(
        op_kind="cluster-join",
        label="Join clusters",
        params=params,
        fn=build,
        expected_revision=body.expected_revision,
    )
    payload = _design_response_with_geometry(
        updated, validation, preserve_feature_log_id=entry.id
    )
    payload["join"] = report
    return payload
