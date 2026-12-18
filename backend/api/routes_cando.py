"""
CanDo FEM job routes — create, inspect, control, and display.

Sibling of ``routes_mrdna.py`` (mrDNA jobs), simplified: a CanDo job runs the
native FEM shape predictor in-process (no external simulator, no GPU), so there
is no availability probe and no subprocess to kill.  The two "engines" are the
solver modes — Coarse = linear preview, Fine = nonlinear corotational solve.
All routes prefixed with /api.  Mounted in ``backend/api/main.py``.

Route summary
─────────────
POST   /cando/jobs                 create + run a FEM shape-prediction job
GET    /cando/jobs                  list all jobs
GET    /cando/jobs/{id}             single job status
GET    /cando/jobs/{id}/progress    overall progress fraction + ETA
POST   /cando/jobs/{id}/start       start or resume a queued/stopped/failed job
POST   /cando/jobs/{id}/stop        stop a running job (best-effort cancel)
DELETE /cando/jobs/{id}             delete job + generated files
GET    /cando/jobs/{id}/snapshot-geometry  full geometry of the job's OWN design snapshot
GET    /cando/jobs/{id}/display     predicted positions → applyFemPositions list
GET    /cando/jobs/{id}/thermal-representative-bin compact static 298 K conformation
GET    /cando/jobs/{id}/rmsf        per-bp RMSF (nm) for the flex map (Item 3)
GET    /cando/jobs/{id}/deviation   per-bp deviation from the intended shape + RMSD (Item 3)
GET    /cando/jobs/{id}/cylinders   CanDo-style jointed-cylinder geometry (tubes + joints)
GET    /cando/jobs/{id}/shape-source shared cross-engine descriptors + RMSF bundle (S5/C5)
GET    /cando/jobs/{id}/error-log   failure log for the UI popup
GET    /cando/available             always {available:true} (in-process solver)

Display note: FEM output is Physical-layer only; it never mutates topology.
"""

from __future__ import annotations

from backend.core import simulation_runtime

from backend.api.startup_cache import coalesce_job_reads

import logging
import shutil
from pathlib import Path
from typing import Optional

import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response, FileResponse
from pydantic import BaseModel, Field

from backend.api import state as design_state
from backend.api.assembly import _WORKSPACE_DIR
from backend.core.cando_job import CandoJob, CandoStatus, new_cando_job
from backend.core.cando_runner import (
    is_running,
    job_progress,
    load_display,
    load_rmsf,
    load_thermal_representative,
    load_thermal_representative_bin,
    load_thermal_trajectory,
    prepare_cando_job,
    reconcile_cando_status,
    start_job,
    stop_job,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["cando"])


# ── Helpers ───────────────────────────────────────────────────────────────────


def _workspace() -> Path:
    return simulation_runtime.workspace(_WORKSPACE_DIR)


def _load_job(job_id: str) -> CandoJob:
    try:
        job = CandoJob.load(job_id, _workspace())
    except FileNotFoundError:
        raise HTTPException(404, f"CanDo job {job_id!r} not found")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Failed to load job {job_id}: {exc}")
    return reconcile_cando_status(job, _workspace())


def _current_fingerprint() -> "str | None":
    # Share the document/revision cache with oxDNA and MD. Rehashing the full
    # flattened topology on every list/status poll starves large FEM jobs.
    from backend.core.oxdna_staleness import current_active_design_fingerprint

    return current_active_design_fingerprint()


def _is_out_of_date(job: CandoJob, current_fp: "str | None") -> bool:
    from backend.core.oxdna_staleness import job_out_of_date

    return job_out_of_date(job.design_fingerprint, current_fp)


# ── Request models ────────────────────────────────────────────────────────────


class CreateCandoJobRequest(BaseModel):
    kind: str = Field(
        "predict",
        description="'predict' (plain FEM shape prediction) or 'autorefine' "
        "(tune the loop/skip program, auto-apply it as a reversible "
        "feature-log entry, then cache the FEM analysis of the "
        "refined design so all display modes work on the job).",
    )
    nonlinear: bool = Field(
        True,
        description="Fine (geometrically-nonlinear corotational, "
        "~0.95·CanDo) vs Coarse (linear preview, ~0.92).  For an "
        "autorefine job this is also the per-trial oracle mode.",
    )
    n_steps: int = Field(
        20, ge=1, le=200, description="Corotational load-step count (nonlinear only)"
    )
    with_rmsf: bool = Field(
        True, description="Also compute the free-free NMA per-bp RMSF"
    )
    use_prestress: Optional[bool] = Field(
        None, description="Include register and loop/skip prestress. Auto uses applied "
        "loads only for unstapled shaped parts without marks."
    )
    with_thermal_fluctuations: Optional[bool] = Field(
        None, description="Generate a representative 298 K normal-mode conformation"
    )
    # Job-request annotations (C1/C2): anchors held fixed (Dirichlet BC) + a uniform E-field body
    # load, both threaded into predict_shape(...).  Never a topology edit (Three-Layer Law).
    anchors: Optional[list] = Field(
        None,
        description="Shared oxDNA anchor-scope descriptors "
        "(overhang/cluster/domain/strand/base) held fixed during the solve",
    )
    field: Optional[dict] = Field(
        None,
        description="Uniform E-field {field_pN, dir} — the same "
        "per-nucleotide force oxDNA applies; needs ≥1 anchor (COM drift)",
    )
    autostart: bool = Field(True)
    design_source_path: Optional[str] = Field(
        None, description="Workspace path of the active design"
    )


# ── Create / list / status ────────────────────────────────────────────────────


@router.post("/cando/jobs")
def create_cando_job(body: CreateCandoJobRequest) -> dict:
    """Prepare + run a new CanDo FEM shape-prediction job from the active design."""
    # FastAPI runs this synchronous route in its worker pool, including topology
    # counting, fingerprinting, provenance and preparation for large assemblies.
    design = design_state.get_or_404().without_reference_geometry()
    from backend.core.streptavidin import require_coating_simulation_support

    try:
        require_coating_simulation_support(design, "CanDo")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if not design.helices:
        raise HTTPException(400, "Design has no helices to predict a shape for.")

    name = None
    if body.design_source_path:
        name = Path(body.design_source_path).stem or None
    name = (name or design.metadata.name or "design").replace(" ", "_")

    from backend.api import doc_context
    from backend.core.oxdna_staleness import (
        effective_feature_log_position,
        oxdna_design_fingerprint,
    )
    from backend.physics.oxdna_interface import _strand_nucleotide_order
    from backend.core.project_revisions import record_simulation_revision

    kind = body.kind if body.kind in ("predict", "autorefine") else "predict"
    from backend.physics.fem_posed import default_prestress

    prestress = body.use_prestress
    if kind == "autorefine":
        prestress = True
    elif prestress is None:
        prestress = default_prestress(design)
    thermal = body.with_thermal_fluctuations
    job = new_cando_job(
        design_name=name,
        kind=kind,
        nonlinear=body.nonlinear,
        n_steps=body.n_steps,
        with_rmsf=body.with_rmsf,
        use_prestress=prestress,
        with_thermal_fluctuations=prestress if thermal is None else thermal,
        # Autorefine is a free-free design-optimization loop → don't drive it with anchors/field
        # (they'd change the twist/bend objective); they apply only to a plain predict job.
        anchors=body.anchors if kind == "predict" else None,
        field=body.field if kind == "predict" else None,
        n_nucleotides=len(_strand_nucleotide_order(design)),
        design_source_path=body.design_source_path,
        design_fingerprint=oxdna_design_fingerprint(design),
        feature_log_position=effective_feature_log_position(design),
        # Autorefine auto-applies from its worker thread → bind the job to the current document so
        # the feature-log entry lands on the right design in a multi-doc session.
        doc_id=doc_context.get_current_doc(),
    )
    provenance = record_simulation_revision(_workspace(), design, "cando", job.job_id)
    job.project_id = provenance.project_id
    job.design_revision_id = provenance.revision_id
    job.status = CandoStatus.preparing
    job.save(_workspace())
    logger.info(
        "create_cando_job: job_id=%s design=%s nonlinear=%s",
        job.job_id,
        name,
        body.nonlinear,
    )

    try:
        prepare_cando_job(design, job, _workspace())
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "create_cando_job: prepare FAILED for %s: %s",
            job.job_id,
            exc,
            exc_info=True,
        )
        job.status = CandoStatus.failed
        job.error = f"Preparation failed: {exc}"
        job.save(_workspace())
        return job.to_dict()

    job.status = CandoStatus.queued
    job.save(_workspace())
    if body.autostart:
        start_job(job, _workspace())
    return job.to_dict()


@router.get("/cando/jobs")
@coalesce_job_reads
async def list_cando_jobs() -> list[dict]:
    # Disk scans and status reconciliation must not occupy the HTTP event loop.
    from fastapi.concurrency import run_in_threadpool
    from backend.core.design_disk_usage import schedule_dir_size_warm

    out, to_warm = await run_in_threadpool(_list_cando_jobs)
    schedule_dir_size_warm(to_warm)
    return out


def _list_cando_jobs() -> tuple[list[dict], list]:
    from backend.core.design_disk_usage import dir_size_bytes_cached_only

    ws = _workspace()
    jobs = [reconcile_cando_status(j, ws) for j in CandoJob.list_jobs(ws)]
    current_fp = _current_fingerprint()
    out: list[dict] = []
    to_warm: list = []
    for j in jobs:
        d = j.to_dict()
        d["out_of_date"] = _is_out_of_date(j, current_fp)
        # Cache-only: never block the poll on a multi-GB job-tree stat-walk. An
        # uncached size comes back None (frontend renders it blank) and is filled
        # in by the background warm scheduled above, appearing on the next poll.
        job_dir = j.job_dir(ws)
        size = dir_size_bytes_cached_only(job_dir)
        d["size_bytes"] = size
        if size is None:
            to_warm.append(job_dir)
        if d.get("status") == "running":
            p = job_progress(j, ws)
            d["progress_fraction"] = round(float(p.get("overall") or 0.0), 4)
            d["eta_seconds"] = p.get("eta_seconds")
            phases = p.get("phases") or []
            current = next(
                (phase for phase in phases if float(phase.get("fraction", 0.0)) < 1.0),
                phases[-1] if phases else None,
            )
            if current:
                d["progress_label"] = current.get("label") or current.get("name")
        out.append(d)
    return out, to_warm


@router.get("/cando/jobs/{job_id}")
def get_cando_job(job_id: str) -> dict:
    job = _load_job(job_id)
    d = job.to_dict()
    d["out_of_date"] = _is_out_of_date(job, _current_fingerprint())
    return d


@router.get("/cando/jobs/{job_id}/progress")
async def get_cando_progress(job_id: str) -> dict:
    job = _load_job(job_id)
    return job_progress(job, _workspace())


@router.get("/cando/jobs/{job_id}/error-log")
async def get_cando_error_log(job_id: str) -> dict:
    """Failure detail for the UI's 'Error log' popup."""
    job = _load_job(job_id)
    return {
        "job_id": job_id,
        "status": job.status.value,
        "error": job.error or "",
        "log": job.error or "(no error recorded)",
    }


# ── Control ───────────────────────────────────────────────────────────────────


@router.post("/cando/jobs/{job_id}/start")
@simulation_runtime.start_request(lambda: _workspace(), "cando_jobs")
async def start_cando_job(job_id: str) -> dict:
    job = _load_job(job_id)
    if is_running(job_id):
        return {"ok": True, "message": "Job already running"}
    if job.status in (CandoStatus.running, CandoStatus.completed):
        raise HTTPException(400, f"Job is {job.status.value} — cannot start")
    if job.stages:
        job.stages[0].status = "pending"
        job.stages[0].started_at = None
    job.status = CandoStatus.running
    job.error = None
    job.save(_workspace())
    start_job(job, _workspace())
    return {"ok": True, "job_id": job_id, "status": "running"}


@router.post("/cando/jobs/{job_id}/stop")
async def stop_cando_job(job_id: str) -> dict:
    _load_job(job_id)  # validate existence; native runner owns every status write
    stopped = stop_job(job_id, _workspace())
    if not stopped:
        return {"ok": True, "message": "Job was not actively running"}
    return {"ok": True, "job_id": job_id, "status": "stopping"}


@router.delete("/cando/jobs/{job_id}")
async def delete_cando_job(job_id: str) -> dict:
    ws = _workspace()
    job = _load_job(job_id)
    if is_running(job_id) or job.status == CandoStatus.running:
        raise HTTPException(400, "Stop the CanDo job before deleting it")
    from backend.core.job_archive import purge_index_entry

    jd = job.job_dir(ws)
    if jd.exists():
        shutil.rmtree(jd)
    purge_index_entry(ws, "cando_jobs", job.job_id)
    return {"ok": True, "job_id": job_id}


# ── Display ───────────────────────────────────────────────────────────────────


@router.get("/cando/jobs/{job_id}/snapshot-geometry")
async def get_cando_snapshot_geometry(job_id: str) -> dict:
    return await run_in_threadpool(_get_cando_snapshot_geometry, job_id)


def _get_cando_snapshot_geometry(job_id: str) -> dict:
    """The full geometry of the job's OWN design snapshot — the topology the design
    had when the analysis was run, not live editor state.  The CanDo display modes
    render THIS (hiding the live model) and then overlay the FEM-predicted shape on
    it, so a job whose snapshot differs from the current design (e.g. loops/skips
    added since) still shows the shape on the topology it was solved for.

    Same shape as ``GET /design/geometry`` plus the snapshot ``design`` object:
    ``{ready, design, nucleotides:[...], helix_axes:[{helix_id,start,end,...}]}``.
    """
    from backend.core.deformation import (
        _apply_ovhg_rotations_to_axes,
        deformed_helix_axes,
    )
    from backend.core.design_geometry import _geometry_for_helices
    from backend.core.cando_runner import _load_snapshot_design

    job = _load_job(job_id)
    design = _load_snapshot_design(job.job_dir(_workspace()))
    if design is None or not design.helices:
        return {
            "job_id": job.job_id,
            "ready": False,
            "nucleotides": [],
            "helix_axes": [],
        }

    def _compute() -> tuple[list, list]:
        nucleotides = _geometry_for_helices(design, None, junction_balance=True)
        axes = deformed_helix_axes(design)
        _apply_ovhg_rotations_to_axes(design, axes, nucleotides)
        return nucleotides, axes

    nucleotides, axes = _compute()
    return {
        "job_id": job.job_id,
        "ready": True,
        "design": design.model_dump(mode="json"),
        "nucleotides": nucleotides,
        "helix_axes": axes,
    }


@router.get("/cando/jobs/{job_id}/display")
def get_cando_display(job_id: str) -> dict:
    """Predicted per-nucleotide positions as an applyFemPositions update list."""
    job = _load_job(job_id)
    cached = load_display(job.job_dir(_workspace()))
    if not cached or not cached.get("positions"):
        return {"job_id": job.job_id, "ready": False, "positions": []}
    positions = cached["positions"]
    return {
        "job_id": job.job_id,
        "ready": True,
        "status": job.status.value,
        "solver": cached.get("solver"),
        "n_positions": len(positions),
        "positions": positions,
    }


@router.get("/cando/jobs/{job_id}/rmsf")
def get_cando_rmsf(job_id: str) -> dict:
    """Per-bp RMSF (nm) for the flexibility map (Item 3).  One entry per FEM
    (duplex-core) node: ``{helix_id, bp_index, rmsf_nm}``."""
    job = _load_job(job_id)
    cached = load_rmsf(job.job_dir(_workspace()))
    if not cached or not cached.get("rmsf"):
        return {"job_id": job.job_id, "ready": False, "rmsf": []}
    rmsf = cached["rmsf"]
    vals = [r["rmsf_nm"] for r in rmsf]
    p95 = float(np.percentile(vals, 95)) if vals else None
    return {
        "job_id": job.job_id,
        "ready": True,
        "n": len(rmsf),
        "min_nm": min(vals) if vals else None,
        "p95_nm": p95,
        "max_nm": max(vals) if vals else None,
        "rmsf": rmsf,
    }


@router.get("/cando/jobs/{job_id}/thermal-trajectory")
def get_cando_thermal_trajectory(job_id: str) -> dict:
    """298 K normal-mode ensemble plus its representative final conformation.

    Frames have no physical timestep: this is harmonic ensemble sampling from the
    same modal covariance as RMSF, not Brownian or molecular dynamics.
    """
    job = _load_job(job_id)
    cached = load_thermal_trajectory(job.job_dir(_workspace()))
    if not cached or not cached.get("frames"):
        return {
            "job_id": job.job_id,
            "ready": False,
            "keys": [],
            "frames": [],
            "n_frames": 0,
        }
    return {"job_id": job.job_id, "ready": True, **cached}


@router.get("/cando/jobs/{job_id}/thermal-representative")
async def get_cando_thermal_representative(job_id: str) -> dict:
    """The single deterministic 298 K conformation used by static display modes.

    The full ensemble endpoint remains available, but sending all of its frames to a
    view that consumes only ``representative_positions`` wastes browser parse time and
    memory. Pre-sidecar jobs derive and cache this subset on their first request.
    """
    job = _load_job(job_id)
    cached = await run_in_threadpool(
        load_thermal_representative, job.job_dir(_workspace())
    )
    if not cached or not cached.get("representative_positions"):
        return {
            "job_id": job.job_id,
            "ready": False,
            "n_frames": 0,
            "representative_positions": [],
            "representative_axis": [],
        }
    return {"job_id": job.job_id, "ready": True, **cached}


@router.get("/cando/jobs/{job_id}/thermal-representative-bin")
async def get_cando_thermal_representative_bin(job_id: str) -> Response:
    """Columnar float32 sibling of ``thermal-representative`` for visualization."""
    job = _load_job(job_id)
    payload = await run_in_threadpool(
        load_thermal_representative_bin, job.job_dir(_workspace())
    )
    if not payload:
        return Response(status_code=204)
    return Response(
        content=payload,
        media_type="application/octet-stream",
        headers={"X-NADOC-Uncompressed-Length": str(len(payload))},
    )


@router.get("/cando/jobs/{job_id}/deviation")
def get_cando_deviation(job_id: str) -> dict:
    """Per-nucleotide deviation of the FEM-predicted shape from the design's intended
    (displayed) geometry + the global RMSD (Item 3 deviation map).  Uses the job's own
    design snapshot so the comparison matches what the FEM solved, not live editor state.

    ``{ready, positions:[{helix_id,bp_index,direction,backbone_position,deviation}],
        rmsd_nm, min_deviation, max_deviation, mean_deviation, n}``.
    """
    from backend.core.cando_deviation import compute_deviation
    from backend.core.cando_runner import _load_snapshot_design

    job = _load_job(job_id)
    jd = job.job_dir(_workspace())
    thermal = load_thermal_representative(jd)
    cached = (
        {"positions": thermal["representative_positions"]}
        if (thermal and thermal.get("representative_positions"))
        else load_display(jd)
    )
    if not cached or not cached.get("positions"):
        return {"job_id": job.job_id, "ready": False, "positions": []}
    design = _load_snapshot_design(jd)
    if design is None:
        raise HTTPException(
            500, f"CanDo job {job_id!r} has no design snapshot to compare against"
        )

    result = compute_deviation(design, cached["positions"])
    return {"job_id": job.job_id, "ready": True, **result}


@router.get("/cando/jobs/{job_id}/cylinders")
def get_cando_cylinders(job_id: str) -> dict:
    """CanDo-style "jointed cylinder" geometry of the predicted shape: per-helix axis
    tubes + crossover joint connectors, in the aligned display frame.  Drives the
    "CanDo style output" display toggle.  Uses the job's cached display positions +
    its own design snapshot (crossovers), so it matches what the FEM solved.

    ``{ready, tube_radius_nm, joint_radius_nm, helices:[{helix_id,points}], joints, ...}``.
    """
    from backend.core.cando_cylinders import axis_from_backbones, compute_cylinders
    from backend.core.cando_runner import _load_snapshot_design

    job = _load_job(job_id)
    jd = job.job_dir(_workspace())
    cached = load_display(jd)
    if not cached or not cached.get("positions"):
        return {"job_id": job.job_id, "ready": False, "helices": [], "joints": []}
    design = _load_snapshot_design(jd)
    if design is None:
        raise HTTPException(
            500, f"CanDo job {job_id!r} has no design snapshot for cylinders"
        )

    rmsf_cached = load_rmsf(jd)
    rmsf = rmsf_cached.get("rmsf") if rmsf_cached else None
    # Prefer the solver's cached helix-CENTRE axis nodes; older jobs cached without them
    # fall back to a (wobblier) backbone-midpoint reconstruction, ssDNA still excluded.
    axis_nodes = cached.get("axis") or axis_from_backbones(cached["positions"], rmsf)
    result = compute_cylinders(design, axis_nodes, rmsf)
    return {"job_id": job.job_id, "ready": True, **result}


@router.get("/cando/jobs/{job_id}/shape-source")
async def get_cando_shape_source(job_id: str) -> dict:
    """The CanDo source bundle for the cross-engine comparison card (S5/C5).

    Turns the job's cached FEM display frame + per-bp NMA RMSF into the shared
    ``{engine, descriptors, rmsf, shape_frame, field}`` bundle
    ``build_comparison_report`` consumes — CanDo's ABSOLUTE shape descriptors on the
    rigid dsDNA core + its free-free RMSF (the RMSF reference column).  Uses the job's OWN
    design snapshot for the core mask, so the descriptors match what the FEM solved, not
    live editor state.  Physical-layer only (Three-Layer Law); field emission is deferred
    (``field:None`` for now — see :mod:`backend.core.cando_shape_source`)."""
    from backend.api.skip_twist_tuning import core_reference_geometry
    from backend.core.cando_runner import _load_snapshot_design
    from backend.core.cando_shape_source import build_cando_shape_source

    job = _load_job(job_id)
    jd = job.job_dir(_workspace())
    cached = load_display(jd)
    if not cached or not cached.get("positions"):
        return {"job_id": job.job_id, "ready": False}
    design = _load_snapshot_design(jd)
    if design is None:
        raise HTTPException(
            500, f"CanDo job {job_id!r} has no design snapshot to compare against"
        )

    rmsf_cached = load_rmsf(jd)
    rmsf = rmsf_cached.get("rmsf") if rmsf_cached else None
    reference = await run_in_threadpool(core_reference_geometry, design)
    bundle = await run_in_threadpool(
        build_cando_shape_source, cached["positions"], reference, rmsf=rmsf
    )
    ready = bundle["descriptors"] is not None
    return {"job_id": job.job_id, "ready": ready, **bundle}


@router.get("/cando/available")
async def get_cando_available() -> dict:
    """The CanDo FEM solver runs in-process (scipy) — always available.  Mirrors
    /mrdna/available so the panel's availability check has a uniform shape."""
    return {"available": True, "solver": "native-fem"}


@router.get("/cando/jobs/{job_id}/visualization-bin")
def get_cando_visualization(job_id: str, mode: str = "deform") -> Response:
    """Large-result points/lines; preparation stays off the API event loop."""
    from backend.core.cando_visualization import visualization_file

    job = _load_job(job_id)
    if job.status != CandoStatus.completed:
        raise HTTPException(409, "Visualization requires a completed job")
    try:
        path = visualization_file(job.job_dir(_workspace()), mode)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return FileResponse(
        path,
        media_type="application/octet-stream",
        headers={"X-NADOC-Uncompressed-Length": str(path.stat().st_size)},
    )
