"""
API layer — feature-log seek / geometry-preview route handlers (extracted from crud.py).

This module hosts the read-only "scrub the feature-log timeline and serialise
the resulting geometry" endpoints — the interactive slider seek plus the three
stateless animation pre-bake batch routes. They were factored out of ``crud.py``
following the same template as ``routes_camera_poses.py`` (Refactor 13-B) /
``routes_loop_skip.py`` (10-F).

These four share one reason to change: the **seek-then-serialise-geometry**
contract. They all call the shared seek engine ``_seek_feature_log`` (which
stays in crud.py — it is L4-blocked on the builder/replay engine and is also
called cross-file from assembly.py, so it is shared infrastructure imported
back, NOT cluster-bespoke logic). The *mutating* feature-log routes
(delete / edit / revert / rollback) deliberately STAY in crud.py: they are
welded to the bespoke builder+replay engine (``_edit_dispatch_run`` → the
``_build_*`` builders, ``_replay_minor_op``, ``_topology_substitute``) and
cannot reach bespoke-B=0 without dragging the builders out too.

Routes
------
  POST /design/features/seek            — slider seek; replays log to a position (undo)
  POST /design/features/geometry-batch  — stateless multi-position compact geometry
  POST /design/features/atomistic-batch — stateless multi-position atom positions
  POST /design/features/surface-batch   — stateless multi-position surface meshes

URLs are unchanged from their previous home in crud.py. Mounting is done in
``backend/api/main.py`` via ``app.include_router(...)``.
"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from backend.api.json_response import ORJSONResponse
from pydantic import BaseModel

from backend.api import state as design_state
from backend.api.part_evaluation import EvaluationRequest
from backend.core.part_comparison_projection import ComparisonRequest
from backend.core.part_repair_draft_host import DraftRequest
from backend.core.part_repair_draft_evaluation import DraftEvaluationRequest
from backend.core.part_repair_sources import SourceSelection
from backend.api.part_repair_input_metadata import RepairInputSelection

# Shared kernel/infra helpers that stay in crud.py and are imported back
# (same convention as routes_camera_poses.py / routes_loop_skip.py):
#   _seek_feature_log              — the feature-log replay/seek ENGINE; L4-blocked
#                                    (calls the _build_* builders via _replay_minor_op
#                                    + design_state) AND shared cross-file with
#                                    assembly.py → leave-and-import-back (L13), exempt.
#   _design_replace_response       — the undo/redo/seek response builder (_design_*
#                                    response family, shared kernel) → exempt.
#   _compact_geometry_for_design   — geometry-kernel compaction wrapper (sibling of
#                                    _design_response_with_geometry, calls
#                                    _geometry_for_design) → exempt kernel.
#   _TimingTrace                   — cross-cutting Server-Timing utility used by 6+
#                                    crud handlers → exempt shared utility.
from backend.api.crud import (
    _compact_geometry_for_design,
    _design_replace_response,
    _seek_feature_log,
    _TimingTrace,
)
from backend.core.deformation import deformed_helix_axes
from backend.core.display_placement import measured_display_placement
from backend.core.feature_evaluation import batch_target_groups, optimization_enabled

router = APIRouter()


from backend.api.feature_multi_delete import DeleteFeaturesRequest, delete_features


@router.post("/design/features/delete-selected")
def delete_selected_features(body: DeleteFeaturesRequest):
    from backend.api.json_response import ORJSONResponse
    return ORJSONResponse(delete_features(body))


@router.get("/design/revision")
def get_part_revision():
    from backend.api.part_revision_status import revision_status
    return revision_status()


@router.post("/design/features/repair-inputs")
def inspect_part_repair_inputs(body: RepairInputSelection):
    from backend.api.part_repair_input_metadata import inspect_inputs
    return inspect_inputs(body)


@router.get("/design/features/repair-draft")
def get_part_repair_draft():
    return design_state.get_repair_draft()


@router.post("/design/features/repair-draft")
def update_part_repair_draft(body: DraftRequest):
    return design_state.mutate_repair_draft(body)


@router.post("/design/features/repair-draft/evaluate", status_code=202)
def evaluate_part_repair_draft(body: DraftEvaluationRequest):
    """Check the saved base, then start one existing isolated repair job."""
    return design_state.evaluate_repair_draft(body)


@router.post("/design/features/repair-draft/source/inspect")
def inspect_part_repair_draft_source(body: SourceSelection):
    """Inspect a named binding and return its explicit prior-byte expectation."""
    return design_state.inspect_repair_draft_source(body)


@router.post("/design/features/repair-draft/source", openapi_extra={
    "requestBody": {"required": True, "content": {"application/octet-stream": {
        "schema": {"type": "string", "format": "binary"},
        "description": "Original source bytes; exact selected command size/SHA and family bounds apply."}}},
    "parameters": [{"name": "X-NADOC-Repair-Source", "in": "header", "required": True,
        "schema": {"type": "string", "maxLength": 8192},
        "description": "ASCII JSON returned by source/inspect, including the exact expected_blob receipt."}],
})
async def upload_part_repair_draft_source(request: Request):
    """Stage a proposed source or explicitly restore a published binding."""
    return await design_state.stage_repair_draft_source(request)


@router.post("/design/features/evaluation/jobs", status_code=202)
def start_part_evaluation(body: EvaluationRequest, request: Request = None):
    from backend.api.part_evaluation_jobs import start
    from backend.api.part_strict_reads import CONTEXT_KEY, require_context
    if request is not None and CONTEXT_KEY in request.scope:
        context, _policy = require_context(request)
        return start(body, expected_policy_generation=context.policy_generation)
    return start(body)


@router.get("/design/features/evaluation/jobs/{job_id}")
def get_part_evaluation(job_id: str):
    from backend.api.part_evaluation_jobs import inspect
    return inspect(job_id)


@router.get("/design/features/evaluation/jobs/{job_id}/attachment-completion")
def wait_part_attachment(job_id: str, wait_ms: int = Query(default=1000, ge=1, le=1000)):
    from backend.api.part_evaluation_jobs import wait_attachment
    return wait_attachment(job_id, wait_ms=wait_ms)


@router.delete("/design/features/evaluation/jobs/{job_id}")
def cancel_part_evaluation(job_id: str):
    from backend.api.part_evaluation_jobs import inspect
    return inspect(job_id, cancel=True)


@router.post("/design/features/evaluation/jobs/{job_id}/commit")
def commit_part_evaluation(job_id: str, wait_ms: Annotated[int | None, Query(ge=1, le=1000)] = None):
    from backend.api.part_evaluation_jobs import commit
    if wait_ms is None:
        result = commit(job_id)
    else:
        from backend.api.attachment_completion import complete_attachment
        result = complete_attachment(job_id, wait_ms=wait_ms)
    if 'local_update' in result:
        # Native local projections are already JSON-ready; do not traverse
        # every coordinate again through FastAPI's generic model converter.
        from backend.api.json_response import ORJSONResponse
        return ORJSONResponse(result)
    return result


@router.post("/design/features/evaluation/jobs/{job_id}/comparison")
def compare_part_evaluation(job_id: str, body: ComparisonRequest):
    """Private authored display only; cancel through the existing job endpoint.

    This synchronous handler uses FastAPI's request thread. The existing shared
    admission and five-second spawned-worker deadline bound projection work;
    disconnecting this read neither publishes nor cancels the evaluated repair.
    """
    from backend.api.part_evaluation_jobs import comparison
    # The worker returns bounded JSON primitives after complete native-output
    # checks. Encode here in the request thread rather than make FastAPI walk
    # every coordinate again on the event loop after this handler returns.
    return ORJSONResponse(comparison(job_id, body))


@router.post("/design/features/verification/jobs", status_code=202)
def start_part_verification():
    from backend.api.part_verification_jobs import start
    return start()


@router.get("/design/features/verification/jobs/{job_id}")
def get_part_verification(job_id: str):
    from backend.api.part_verification_jobs import inspect
    return inspect(job_id)


@router.delete("/design/features/verification/jobs/{job_id}")
def cancel_part_verification(job_id: str):
    from backend.api.part_verification_jobs import inspect
    return inspect(job_id, cancel=True)


@router.post("/design/features/verification")
def verify_part_history():
    from backend.api.part_history_verification import verify_current_part
    return verify_current_part()


@router.get("/design/history-support")
def get_part_history_support():
    from backend.api.part_history_support import history_support
    return history_support(design_state.get_or_404())


class SeekFeaturesBody(BaseModel):
    position: int  # -2 = empty (no features); -1 = end (all active); ≥0 = index of last active entry
    sub_position: Optional[int] = None
    """Mid-cluster sub-position. None → cluster's post-state (all children active).
    -2 → cluster's pre-state (no children active). 0..M-1 → first sub_position+1
    children active. Honored only when ``position`` indexes a RoutingClusterLogEntry."""
    preview_token: str | None = None
    known_revision: int | None = None


@router.post("/design/features/preview")
def preview_features(body: SeekFeaturesBody):
    """Quick helix-path preview; no nucleotide generation, validation, or commit."""
    from backend.api.feature_seek_preview import remember

    trace = _TimingTrace()
    source, revision = design_state.get_design_with_revision()
    if source is None:
        raise HTTPException(404, detail="No design loaded")
    with trace.step("seek_log"):
        target = _seek_feature_log(source, body.position, body.sub_position)
    with trace.step("preview_axes"):
        axes = deformed_helix_axes(target)
    current, current_revision = design_state.get_design_with_revision()
    if current is not source or current_revision != revision:
        raise HTTPException(409, detail="Design changed while preparing preview.")
    token = remember(source, revision, target, body.position, body.sub_position)
    return trace.attach(ORJSONResponse({
        "preview_token": token, "revision": revision, "design_id": source.id,
        "helix_axes": axes,
    }))


@router.post("/assembly/instances/{instance_id}/features/preview")
def preview_instance_features(instance_id: str, body: SeekFeaturesBody):
    """The same read-only preview for an assembly's selected source part.

    The regular instance commit retains shared-source persistence and mate
    resolution. It re-evaluates against the current source instead of holding a
    document token across external file changes.
    """
    from backend.api import assembly_state
    from backend.api.assembly import _find_instance, _load_design_from_source, _assembly_source_path

    assembly = assembly_state.get_or_404()
    instance = _find_instance(assembly, instance_id)
    source = _load_design_from_source(instance.source, _assembly_source_path(assembly))
    target = _seek_feature_log(source, body.position, body.sub_position)
    return {"helix_axes": deformed_helix_axes(target),
            "transform": instance.transform.values}


@router.get("/design/features/capabilities")
def get_part_feature_capabilities() -> dict:
    """Executor availability only; this endpoint does not certify a design."""
    from backend.api.part_proof_commands import capabilities
    return capabilities()


@router.get("/design/features/evaluation-plan")
def get_evaluation_plan(position: int = -1, sub_position: int | None = None) -> dict:
    """Explain target-local overwrite proofs without changing state or decoding history."""
    from backend.core.feature_evaluation import evaluation_plan

    return evaluation_plan(design_state.get_or_404(), position, sub_position)


@router.get("/design/features/dependencies")
def get_feature_dependencies() -> dict:
    from backend.api.part_history_dependencies import current_dependencies
    return current_dependencies()


@router.post("/design/features/seek", status_code=200)
def seek_features(body: SeekFeaturesBody):
    """Replay the feature log up to the given position, updating derived geometry fields.

    Pushes to the undo stack so seek can be undone via Ctrl+Z.
    position = -1 means seek to end (restore all features).

    Response shape mirrors undo/redo:
      • cluster-only diff_kind when the seek changes only cluster_transforms
        (common when slider-scrubbing through cluster_op entries) — frontend
        applies a delta in-place via _applyClusterUndoRedoDeltas, no backend
        geometry recompute beyond what _seek_feature_log already did.
      • Embedded full-geometry response otherwise — saves the legacy
        getGeometry() second round-trip the slider previously paid on every
        click.

    Per-step wall-clock is exposed in the ``Server-Timing`` response header
    so the frontend (`_request` in client.js) can log it next to the network
    round-trip time.
    """
    from backend.core.validator import validate_design

    trace = _TimingTrace()
    # _seek_feature_log is copy-on-write: it returns a new Design and never mutates
    # its input.  Retaining the current object as the response-diff baseline avoids
    # a full deep copy of every helix, strand, snapshot and loadout on each slider
    # notch — a major cost on large designs.
    with trace.step("get_prev"):
        prev, revision = design_state.get_design_with_revision()
        if prev is None:
            raise HTTPException(404, detail="No design loaded")
    with trace.step("seek_log"):
        if body.preview_token:
            from backend.api.feature_seek_preview import consume
            updated = consume(body.preview_token, prev, revision, body.position, body.sub_position)
        else:
            updated = _seek_feature_log(prev, body.position, body.sub_position)
    with trace.step("commit_state"):
        design_state.set_design(updated, expected_revision=revision)
    with trace.step("validate"):
        report = validate_design(updated)
    with trace.step("response"):
        # Seeking preserves every history body. A client holding this exact
        # revision can merge them safely; cold/legacy callers still get all bodies.
        payload = _design_replace_response(prev, updated, report, trace=trace,
            full_feature_log=body.known_revision != revision)
    return trace.attach(ORJSONResponse(payload))


class GeometryBatchBody(BaseModel):
    positions: list[int]  # e.g. [-2, 0, 1, -1]; duplicates ignored
    include_topology: bool = False


@router.post("/design/features/geometry-batch", status_code=200)
def geometry_batch(body: GeometryBatchBody) -> dict:
    """Return pre-computed geometry for multiple feature-log positions in one call.

    Stateless — does NOT change the active design cursor or push to the undo stack.
    Used by the animation player to pre-bake keyframe states before playback so that
    all geometry interpolation is client-side and frame-accurate.

    Geometry is shipped in COMPACT per-helix-per-direction parallel-array form
    (``nucleotides_compact``) — ~50% smaller wire and ~50% faster to parse than
    the legacy per-nuc dict list. Frontend ``animation_player`` re-materialises
    the lookup maps it actually needs (posMap / bnMap / strandSet / helixSet).

    Returns: { "<position>": { nucleotides_compact, helix_axes }, ... }
    """
    design = design_state.get_or_404()
    result: dict[str, dict] = {}
    groups = batch_target_groups(design, body.positions, optimized=optimization_enabled())
    for position, aliases in groups.items():
        d = _seek_feature_log(design, position)
        entry = {
            "nucleotides_compact": _compact_geometry_for_design(
                d,
                measured_positioning=measured_display_placement(),
                junction_balance=True,
            ),
            "helix_axes": deformed_helix_axes(d),
            "cluster_transforms": [c.model_dump(mode="json") for c in d.cluster_transforms],
            # Historical rendering needs historical routing, including sites no
            # longer present in the editor. Never transfer snapshot history here.
            "display_design": d.model_dump(mode="json", exclude={
                "feature_log", "animations", "camera_poses",
            }),
        }
        for alias in aliases:
            result[str(alias)] = entry
    return result


@router.post("/design/features/atomistic-batch", status_code=200)
def atomistic_batch(body: GeometryBatchBody) -> dict:
    """Return flat atom-position arrays for multiple feature-log positions in one call.

    Stateless — does NOT change the active design cursor or push to the undo stack.
    Used by the animation player to pre-bake atomistic states before playback.

    Returns: { "<position>": [x0,y0,z0, x1,y1,z1, ...], ... }
    Positions are indexed by atom serial (same order as GET /design/atomistic).
    """
    from backend.core.atomistic import build_atomistic_model, atomistic_positions_flat, atomistic_to_json

    design = design_state.get_or_404()
    result: dict[str, list | dict] = {}
    groups = batch_target_groups(design, body.positions, optimized=optimization_enabled())
    for position, aliases in groups.items():
        d = _seek_feature_log(design, position)
        model = build_atomistic_model(d, strand_loop_display=True)
        entry = atomistic_positions_flat(model)
        if body.include_topology:
            entry = {**atomistic_to_json(model), "positions": entry}
        for alias in aliases:
            result[str(alias)] = entry
    return result


class SurfaceBatchBody(BaseModel):
    positions: list[int]
    color_mode: str = "strand"
    probe_radius: float = 0.28
    grid_spacing: float = 0.20
    radius_inflate: float = 1.30
    smooth: int = 15


@router.post("/design/features/surface-batch", status_code=200)
def surface_batch(body: SurfaceBatchBody) -> dict:
    """Return full mesh data for multiple feature-log positions in one call.

    Stateless — does NOT change the active design cursor or push to the undo stack.
    Used by the animation player to pre-bake surface states before playback.

    Returns { "<position>": { vertices, faces, vertex_colors? }, ... }.
    Both vertices and faces are included because different feature-log positions can
    produce different marching-cubes topologies (different vertex counts), so the
    frontend needs to rebuild the geometry buffer when topology changes mid-animation.

    When color_mode='strand', per-vertex RGB triples are included so the surface
    mesh keeps its strand-coloured look through topology rebuilds during animation
    playback — without this, _rebuildTopology has nothing to attach as a color
    attribute and would fall back to uniform grey.
    """
    from backend.core.atomistic import build_atomistic_model
    from backend.core.surface import compute_surface, smooth_mesh, surface_to_json

    design = design_state.get_or_404()
    result: dict[str, dict] = {}
    groups = batch_target_groups(design, body.positions, optimized=optimization_enabled())
    for position, aliases in groups.items():
        d = _seek_feature_log(design, position)
        model = build_atomistic_model(d, strand_loop_display=True)
        if not model.atoms:
            for alias in aliases:
                result[str(alias)] = {"vertices": [], "faces": [], "vertex_nuc_ids": []}
            continue
        mesh = compute_surface(
            model.atoms,
            grid_spacing=body.grid_spacing,
            probe_radius=body.probe_radius,
            radius_scale=1.2 * body.radius_inflate,
        )
        mesh = smooth_mesh(mesh, iterations=body.smooth)
        verts = [round(float(v), 5) for v in mesh.vertices.ravel()]
        faces = [int(f) for f in mesh.faces.ravel()]
        entry: dict = {"vertices": verts, "faces": faces, "vertex_nuc_ids": mesh.vertex_nuc_ids}
        if body.color_mode == "strand":
            full = surface_to_json(mesh, d, color_mode="strand")
            vc = full.get("vertex_colors")
            if vc:
                # 4 decimals is more than enough for 8-bit display precision and
                # keeps the bake payload compact for many-keyframe animations.
                entry["vertex_colors"] = [round(float(c), 4) for c in vc]
        for alias in aliases:
            result[str(alias)] = entry
    return result
