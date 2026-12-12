"""
API layer — FastAPI application entry point.

Serves the REST API for design CRUD and geometry queries.
In development, the Vite frontend runs on a separate port and proxies /api
to this server.  In production, this server also serves the built frontend
from frontend/dist via StaticFiles.
"""

from __future__ import annotations

import asyncio
import logging
import os
import contextlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from backend.api.json_response import ORJSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import library_events, session_cache
from backend.api.routes_library_open import router as library_open_router
from backend.api.assembly import _WORKSPACE_DIR
from backend.api.assembly import router as assembly_router
from backend.api.crud import router as crud_router
from backend.api.part_selection_save import router as part_selection_save_router
from backend.api.doc_context import DocContextMiddleware
from backend.api.part_strict_http import StrictPartDispatch
from backend.api.routes_placement_integrity import router as placement_integrity_router, native_placement_exception_handler
from backend.core.native_full_placement import NativePlacementError
from backend.api.surface_progress import (
    SurfaceProgressMiddleware,
    router as surface_progress_router,
)
from backend.api.documents import router as documents_router
from backend.api.routes import router
from backend.api.routes_animations import router as animations_router
from backend.api.routes_assembly_animations import router as assembly_animations_router
from backend.api.routes_chain_sim import router as chain_sim_router
from backend.api.routes_assembly_belts import router as assembly_belts_router
from backend.api.routes_assembly_configs import router as assembly_configs_router
from backend.api.routes_assembly_connectors import router as assembly_connectors_router
from backend.api.routes_assembly_frames import router as assembly_frames_router
from backend.api.routes_assembly_gears import router as assembly_gears_router
from backend.api.routes_assembly_history import router as assembly_history_router
from backend.api.routes_assembly_geometry import router as assembly_geometry_router
from backend.api.routes_assembly_patterns import router as assembly_patterns_router
from backend.api.routes_assembly_groups import router as assembly_groups_router
from backend.api.routes_assembly_joints import router as assembly_joints_router
from backend.api.routes_assembly_linkers import router as assembly_linkers_router
from backend.api.routes_assembly_loadouts import router as assembly_loadouts_router
from backend.api.routes_design_loadouts import router as design_loadouts_router
from backend.api.routes_dimensions import router as dimensions_router
from backend.api.routes_design_interchange import router as design_interchange_router
from backend.api.routes_connection_versions import router as connection_versions_router
from backend.api.routes_overhang_connections import router as overhang_connections_router
from backend.api.routes_overhang_bindings import router as overhang_bindings_router
from backend.api.routes_overhang_sequences import router as overhang_sequences_router
from backend.api.routes_hairpin_dimer import router as hairpin_dimer_router
from backend.api.routes_relaxation import router as relaxation_router
from backend.api.routes_assembly_overhangs import router as assembly_overhangs_router
from backend.api.routes_assembly_polymerize import router as assembly_polymerize_router
from backend.api.routes_assembly_validation import router as assembly_validation_router
from backend.api.routes_design_readiness import router as design_readiness_router
from backend.api.routes_assembly_workspace import router as assembly_workspace_router
from backend.api.assembly_edit_context import router as assembly_edit_context_router
from backend.api.assembly_source_update_command import router as assembly_source_update_router
from backend.api.routes_presentations import router as presentations_router
from backend.api.routes_camera_poses import router as camera_poses_router
from backend.api.routes_cluster import router as cluster_router
from backend.api.routes_runpod import router as runpod_router
from backend.api.routes_cluster_joints import router as cluster_joints_router
from backend.api.routes_cluster_join import router as cluster_join_router
from backend.api.routes_clusters import router as clusters_router
from backend.api.routes_part_group_organization import router as part_group_organization_router
from backend.api.routes_nucleotide_transforms import router as nucleotide_transforms_router
from backend.api.routes_deformation import router as deformation_router
from backend.api.routes_part_deformation_preview import router as deformation_preview_router
from backend.api.routes_display_geometry import router as display_geometry_router
from backend.api.routes_display_metadata import router as display_metadata_router
from backend.api.routes_presentation_checkpoints import router as presentation_checkpoints_router
from backend.api.routes_export_3dprint import router as export_3dprint_router
from backend.api.routes_export_md import router as export_md_router
from backend.api.routes_export_structure import router as export_structure_router
from backend.api.routes_extensions import router as extensions_router
from backend.api.routes_feature_log import router as feature_log_router
from backend.api.routes_multi_view import router as multi_view_router
from backend.api.routes_part_element_copy import router as part_element_copy_router
from backend.api.routes_part_cadnano_import import router as part_cadnano_import_router
from backend.api.routes_sequences import router as sequences_router
from backend.api.routes_benchmark import router as benchmark_router
from backend.api.routes_engines import router as engines_router
from backend.api.routes_flexible_segments import router as flexible_segments_router
from backend.api.routes_duplex import router as duplex_router
from backend.api.routes_fs import router as fs_router
from backend.api.routes_loop_skip import router as loop_skip_router
from backend.api.routes_jobs import router as jobs_router
from backend.api.routes_md import router as md_router
from backend.api.routes_cando import router as cando_router
from backend.api.routes_cando_autorefine import router as cando_autorefine_router
from backend.api.routes_snupi import router as snupi_router
from backend.api.routes_solver_cluster import router as solver_cluster_router
from backend.api.routes_exp import router as exp_router
from backend.api.routes_blade import router as blade_router
from backend.api.routes_mrdna import router as mrdna_router
from backend.api.routes_md_metrics import router as md_metrics_router
from backend.api.routes_md_thinning import router as md_thinning_router
from backend.api.routes_md_plan import router as md_plan_router
from backend.api.routes_md_runtime import router as md_runtime_router
from backend.api.routes_md_queue import router as md_queue_router
from backend.api.routes_oxdna import router as oxdna_router
from backend.api.routes_lammps import router as lammps_router
from backend.api.routes_oxdna_live import router as oxdna_live_router
from backend.api.routes_autorefine import router as autorefine_router
from backend.api.routes_oxdna_metrics import router as oxdna_metrics_router
from backend.api.routes_shape_metrics import router as shape_metrics_router
from backend.api.routes_system import router as system_router
from backend.api.routes_vr import router as vr_router
from backend.api.routes_vr_tours import router as vr_tours_router, shutdown_tours
from backend.api.routes_vr_scene import router as vr_scene_router
from backend.api.vr_ligation import router as vr_ligation_router
from backend.api.vr_clipboard import router as vr_clipboard_router
from backend.api.vr_join import router as vr_join_router
from backend.api.vr_view_tools import router as vr_view_tools_router
from backend.api.vr_references import router as vr_references_router
from backend.api.vr_share import router as vr_share_router
from backend.api.vr_feature_log import router as vr_feature_log_router
from backend.api.vr_simulations import router as vr_simulations_router
from backend.api.vr_prompts import router as vr_prompts_router
from backend.api.vr_routing import router as vr_routing_router
from backend.api.routes_sweep import router as sweep_router
from backend.api.routes_revolute import router as revolute_router
from backend.api.routes_corner import router as corner_router
from backend.api.routes_corner_phase_viewer import router as corner_phase_viewer_router
from backend.api.routes_bevel import router as bevel_router
from backend.api.routes_part_sweep_preview import router as sweep_preview_router
from backend.api.routes_part_transform_preview import router as transform_preview_router
from backend.api.routes_frame_extrusion import router as frame_extrusion_router
from backend.api.routes_simulate import router as simulate_router
from backend.api.routes_primitives import router as primitives_router
from backend.api.routes_protein import router as protein_router
from backend.api.routes_part_inputs import router as part_inputs_router
from backend.api.routes_part_recipe_recovery import router as part_recipe_recovery_router
from backend.api.routes_photoproducts import router as photoproducts_router
from backend.api.routes_nanoparticles import router as nanoparticles_router
from backend.api.routes_generate_design import router as generate_design_router
from backend.api.routes_project_collaboration import router as project_collaboration_router
from backend.api.routes_peg_setup import router as peg_setup_router
from backend.api.routes_namd_peg_surfaces import router as namd_peg_surfaces_router
from backend.api.routes_namd_gold import router as namd_gold_router
from backend.api.routes_namd_setup_presets import router as namd_setup_presets_router
from backend.api.routes_peg_qualification import router as peg_qualification_router
from backend.api.routes_assign_sequences import router as assign_sequences_router
from backend.api.routes_scaffold_register import router as scaffold_register_router
from backend.api.routes_scaffold_routing import router as scaffold_routing_router
from backend.api.ws import router as ws_router
from backend.core.namd_runner import resume_interrupted_jobs
from backend.core.cpd_forcefield import CpdCapabilityError

logger = logging.getLogger(__name__)

# How often the MD supervisor scans for interrupted NAMD jobs to (re)launch.
# NAMD segments run for minutes-to-hours, so a coarse cadence is plenty and keeps
# /proc + reconciliation overhead negligible.
_MD_SUPERVISOR_INTERVAL_S = 30.0


async def _md_supervisor_loop() -> None:
    """Periodically relaunch MD jobs interrupted by a server/runner death.

    Runs the (blocking) supervisor pass in a worker thread so health-check I/O
    never stalls the event loop.  Resilient to per-pass errors.
    """
    if os.environ.get('NADOC_DISABLE_MD_SUPERVISOR') == '1':
        return  # Isolated browser servers must not adopt the user's live jobs.
    while True:
        try:
            from backend.core.md_preparation_recovery import resume_preparations
            await resume_preparations(_WORKSPACE_DIR)
            resumed = await asyncio.to_thread(resume_interrupted_jobs, _WORKSPACE_DIR)
            if resumed:
                logger.info("MD supervisor resumed jobs: %s", ", ".join(resumed))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MD supervisor pass failed")
        # A restart can interrupt the CPU-heavy indexing phase after every Alpine byte
        # is already local. Resume it without requiring a new SSH/Duo session.
        try:
            from backend.core.md_executor import resume_local_processing_jobs

            finalized = await resume_local_processing_jobs(_WORKSPACE_DIR, defer_processing=True)
            if finalized:
                logger.info("MD supervisor scheduled downloaded jobs for finalization: %s", ", ".join(finalized))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MD local result finalization pass failed")
        # Remote (Alpine/SLURM) jobs: poll squeue/sacct + fetch on completion.  Runs
        # on this (main) loop because the asyncssh session is bound to it; a no-op
        # when disconnected.
        try:
            from backend.core.md_executor import poll_remote_jobs

            from backend.core.cluster_engine_supervisor import poll_cluster_engines
            await asyncio.to_thread(poll_cluster_engines, _WORKSPACE_DIR)
            touched = await poll_remote_jobs(_WORKSPACE_DIR)
            if touched:
                logger.info("MD supervisor polled remote jobs: %s", ", ".join(touched))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MD remote poll pass failed")
        # Chain executor (P2): advance any queued multi-stage MdPipeline chain — spawn
        # stage N when stage N-1 completes; a halted chain waits for a manual resume.
        try:
            from backend.api.routes_md import advance_chains

            advanced = await advance_chains(_WORKSPACE_DIR)
            if advanced:
                logger.info("MD supervisor advanced chains: %s", ", ".join(advanced))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MD chain advance pass failed")
        # NAMD run queue: the machine runs one job at a time, so when nothing is in
        # flight, start whatever the user queued behind the run that just finished.
        try:
            from backend.api.routes_md_queue import advance_md_queue

            started = await advance_md_queue(_WORKSPACE_DIR)
            if started:
                logger.info("MD supervisor started queued jobs: %s", ", ".join(started))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MD queue advance pass failed")
        # Vacuum pre-stage (Aksimentiev §3.2): when the in-vacuo shape relaxation
        # finishes, spawn the solvated run seeded from its relaxed coordinates.
        try:
            from backend.api.routes_md import advance_vacuum_prestages

            seeded = await advance_vacuum_prestages(_WORKSPACE_DIR)
            if seeded:
                logger.info(
                    "MD supervisor spawned solvated runs from vacuum pre-stages: %s",
                    ", ".join(seeded),
                )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("MD vacuum pre-stage advance pass failed")
        await asyncio.sleep(_MD_SUPERVISOR_INTERVAL_S)


async def _terminate_runpod_pods() -> None:
    """Destroy every pod this process still owns.  Best-effort; never blocks shutdown.

    **Skipped on a dev-server RELOAD.**  `just dev` runs uvicorn with
    ``--reload --reload-dir backend``, so saving any backend file used to tear the server
    down and destroy a live, paid, multi-day GPU run with it — a 200 ns production died at
    0.4% exactly this way.  A reload is not the last moment we can reach the pod: another
    process is starting immediately, and ``POST /runpod/connect`` re-attaches to any pod a
    still-running job record claims (see ``runpod_supervisor.adoptable_pods``).

    On a REAL shutdown this still fires: nothing watches the pod once we exit, and the next
    startup's reap is a crash safety net, not a reason to leave a pod billing while the app
    is closed.  ``under_reloader`` fails toward False — i.e.
    toward terminating — so a detection failure costs a dev run, never a leaked pod.
    """
    try:
        from backend.api import routes_runpod
        from backend.core import runpod_supervisor
        from backend.core.dev_reload import under_reloader

        session = routes_runpod._SESSION  # noqa: SLF001
        if not session.is_connected():
            return
        live = runpod_supervisor.running_job_ids()
        protected: list[str] = []
        legacy: list[str] = []
        from backend.core.md_job import MdJob

        for job_id in live:
            try:
                job = MdJob.load(job_id, _WORKSPACE_DIR)
            except Exception:  # noqa: BLE001
                legacy.append(job_id)
                continue
            (protected if job.runpod_terminate_after else legacy).append(job_id)

        if protected:
            # These pods carry a provider-owned terminateAfter deadline. NADOC exiting
            # is no longer authority to destroy healthy science; the next process adopts
            # them, and RunPod itself enforces the worst-case bill if it never does.
            from backend.core import runpod_api

            runpod_api.set_handoff(True)
            logger.warning(
                "runpod: leaving %d provider-expiring pod(s) running across shutdown: %s",
                len(protected),
                ", ".join(protected),
            )

        if legacy and under_reloader():
            # Skipping the loop below is NOT enough. The pod dies in ``client.pod()``'s
            # finally, and that fires on the CancelledError every in-flight task gets at
            # process exit — so the run would be torn down on the unwind regardless. The
            # flag is what actually suppresses it.
            from backend.core import runpod_api

            runpod_api.set_handoff(True)
            logger.warning(
                "runpod: dev-server RELOAD — leaving %d pod(s) up for the next process to "
                "adopt (%s). Reconnect to RunPod if it does not re-attach; an unadopted "
                "pod bills until it is reaped.",
                len(legacy),
                ", ".join(legacy),
            )
            return
        for job_id in legacy:
            with contextlib.suppress(Exception):
                await runpod_supervisor.stop_job(job_id, client=session.client)
    except Exception:  # noqa: BLE001 — shutdown must not raise
        logger.warning("runpod: pod cleanup on shutdown failed", exc_info=True)


def _begin_runpod_reload_handoff() -> bool:
    """Arm pod handoff synchronously at the first instant shutdown begins.

    This must run before ANY await in lifespan teardown. With uvicorn's five-second
    graceful timeout, cancelling/awaiting another task first allowed the pod-owning task
    to unwind before the later cleanup hook set the flag.
    """
    try:
        from backend.core import runpod_api
        from backend.core.dev_reload import under_reloader

        if under_reloader():
            runpod_api.set_handoff(True)
            return True
    except Exception:  # noqa: BLE001 — fail toward teardown, never a leaked pod
        logger.warning("runpod: could not arm reload handoff", exc_info=True)
    return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Server startup/shutdown hook."""
    from backend.core.surface_acceleration import initialize_surface_cuda

    surface_cuda_ready = await asyncio.to_thread(initialize_surface_cuda)
    logger.info(
        "Surface acceleration: %s",
        "CUDA ready" if surface_cuda_ready else "CPU fallback",
    )
    _WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    from backend.core import alpine_operations

    alpine_operations.configure(_WORKSPACE_DIR)
    # NAMD's portable default lives with every other NADOC job.  Create it eagerly so a
    # fresh checkout has a real download target before the Job Wizard first inspects it.
    (_WORKSPACE_DIR / "md_jobs").mkdir(parents=True, exist_ok=True)
    library_events.start(_WORKSPACE_DIR)
    # Restore any cached in-progress document, then start the autosave thread.
    session_cache.start(_WORKSPACE_DIR)
    # Import numerical code once in a source-free attachment worker. Picker
    # preparation only reserves this process; it never reconstructs a part.
    from backend.api.nanoparticle_attachment_warmup import prime as prime_attachment_worker
    prime_attachment_worker()
    # Resume any NAMD jobs interrupted by a previous shutdown, then keep watching.
    md_supervisor = asyncio.create_task(_md_supervisor_loop())
    # Connect RunPod from the stored key ($RUNPOD_API_KEY / ~/.runpod_key). Backgrounded:
    # it talks to RunPod over the network, and a slow or unreachable API must not hold the
    # whole server's startup. Doing it at all is what lets the orphan reaper run without
    # waiting for a human to open the wizard and re-paste a key.
    from backend.api import routes_runpod

    runpod_connect = asyncio.create_task(routes_runpod.autoconnect())
    from backend.video.durable_recovery import recovery_loop
    video_recovery = asyncio.create_task(recovery_loop())
    yield
    # FIRST shutdown instruction: setting this after even one await has killed live pods.
    _begin_runpod_reload_handoff()
    video_recovery.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await video_recovery
    from backend.api.vr_lifecycle import shutdown as shutdown_vr
    await asyncio.to_thread(shutdown_vr)
    await asyncio.to_thread(shutdown_tours)
    from backend.api.nanoparticle_attachment_warmup import shutdown as shutdown_attachment_warmup
    await asyncio.to_thread(shutdown_attachment_warmup)
    from backend.api.corner_background import shutdown as shutdown_corners
    await asyncio.to_thread(shutdown_corners)
    runpod_connect.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await runpod_connect
    # A RunPod pod bills from creation to termination, so a clean shutdown kills anything
    # we started.  (An UNCLEAN death is now caught by the next startup: autoconnect resolves
    # the stored key and reaps the orphans, which is exactly what a memory-only key made
    # impossible.)
    await _terminate_runpod_pods()
    md_supervisor.cancel()
    try:
        await md_supervisor
    except asyncio.CancelledError:
        pass
    session_cache.stop()
    library_events.stop()


app = FastAPI(
    title="NADOC API",
    description="Not Another DNA Origami CAD — backend API",
    version="0.2.0",
    lifespan=lifespan,
    # orjson is ~3-5× faster than the stdlib json encoder on geometry-heavy
    # responses (50K+ nucleotide dicts → multi-MB JSON). All endpoints that
    # return a dict get this default — endpoints that explicitly construct
    # JSONResponse / ORJSONResponse pick their own encoder.
    default_response_class=ORJSONResponse,
)

from backend.core.memory_budget import MemoryBudgetExceeded


@app.exception_handler(MemoryBudgetExceeded)
async def _memory_budget_error_handler(request, exc):
    return ORJSONResponse(status_code=409,
                         content={'detail': str(exc), 'code': 'memory_budget_exceeded'})


@app.exception_handler(CpdCapabilityError)
async def _cpd_capability_error_handler(request, exc):
    """Turn the deliberate CPD fail-closed exception into an actionable API error."""
    return ORJSONResponse(
        status_code=409,
        content={"detail": {"code": "cpd_parameters_unavailable", "message": str(exc)}},
    )


# Bind each request's document (X-NADOC-Doc header / ?doc=) to a ContextVar so
# state.py / assembly_state.py resolve the right per-document session.  Pure-ASGI
# middleware (not BaseHTTPMiddleware) so the value propagates to the endpoint.
app.add_middleware(SurfaceProgressMiddleware)
app.add_middleware(DocContextMiddleware)

# Structural exports and geometry payloads are highly compressible text. A
# Voltron-scale PDB is ~34 MB uncompressed but ~8.5 MB at gzip level 3; browsers
# transparently decode Content-Encoding while preserving the downloaded .pdb.
# Level 3 captures almost all of the transfer reduction without adding meaningful
# delay to an already CPU-heavy export (~0.45 s in the Voltron benchmark).
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=3)

# Allow Vite dev server (port 5173) to call the API in development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
# Outermost user middleware: strict unknown routes must not reach CORS preflight
# or compatibility handlers. The host default remains compatibility.
app.add_middleware(StrictPartDispatch)

app.add_exception_handler(NativePlacementError, native_placement_exception_handler)
app.include_router(placement_integrity_router, prefix="/api")
app.include_router(dimensions_router, prefix="/api")
app.include_router(router, prefix="/api")
app.include_router(surface_progress_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(crud_router, prefix="/api")
app.include_router(part_selection_save_router, prefix="/api")
app.include_router(design_loadouts_router, prefix="/api")
app.include_router(generate_design_router, prefix="/api")
app.include_router(design_interchange_router, prefix="/api")
app.include_router(connection_versions_router, prefix="/api")
app.include_router(overhang_connections_router, prefix="/api")
app.include_router(overhang_bindings_router, prefix="/api")
app.include_router(overhang_sequences_router, prefix="/api")
app.include_router(hairpin_dimer_router, prefix="/api")
app.include_router(relaxation_router, prefix="/api")
app.include_router(loop_skip_router, prefix="/api")
app.include_router(camera_poses_router, prefix="/api")
app.include_router(clusters_router, prefix="/api")
app.include_router(part_group_organization_router, prefix="/api")
app.include_router(nucleotide_transforms_router, prefix="/api")
app.include_router(cluster_router, prefix="/api")
app.include_router(runpod_router, prefix="/api")
app.include_router(cluster_joints_router, prefix="/api")
app.include_router(cluster_join_router, prefix="/api")
app.include_router(animations_router, prefix="/api")
app.include_router(chain_sim_router, prefix="/api")
app.include_router(simulate_router, prefix="/api")
app.include_router(extensions_router, prefix="/api")
app.include_router(feature_log_router, prefix="/api")
app.include_router(multi_view_router, prefix="/api")
app.include_router(part_element_copy_router, prefix="/api")
app.include_router(part_cadnano_import_router, prefix="/api")
app.include_router(deformation_router, prefix="/api")
app.include_router(deformation_preview_router, prefix="/api")
app.include_router(display_geometry_router, prefix="/api")
app.include_router(vr_router, prefix="/api")
app.include_router(vr_tours_router, prefix="/api")
app.include_router(vr_scene_router, prefix="/api")
app.include_router(vr_ligation_router, prefix="/api")
app.include_router(vr_clipboard_router, prefix="/api")
app.include_router(vr_join_router, prefix="/api")
app.include_router(vr_view_tools_router, prefix="/api")
app.include_router(vr_share_router, prefix="/api")
app.include_router(vr_references_router, prefix="/api")
app.include_router(vr_simulations_router, prefix="/api")
app.include_router(vr_feature_log_router, prefix="/api")
app.include_router(vr_routing_router, prefix="/api")
app.include_router(vr_prompts_router, prefix="/api")
app.include_router(frame_extrusion_router, prefix="/api")
app.include_router(sweep_router, prefix="/api")
app.include_router(revolute_router, prefix="/api")
app.include_router(corner_router, prefix="/api")
app.include_router(corner_phase_viewer_router, prefix="/api")
app.include_router(bevel_router, prefix="/api")
app.include_router(sweep_preview_router, prefix="/api")
app.include_router(transform_preview_router, prefix="/api")
app.include_router(display_metadata_router, prefix="/api")
app.include_router(presentation_checkpoints_router, prefix="/api")
app.include_router(flexible_segments_router, prefix="/api")
app.include_router(duplex_router, prefix="/api")
app.include_router(export_3dprint_router, prefix="/api")
app.include_router(export_md_router, prefix="/api")
app.include_router(export_structure_router, prefix="/api")
app.include_router(sequences_router, prefix="/api")
app.include_router(scaffold_routing_router, prefix="/api")
app.include_router(assign_sequences_router, prefix="/api")
app.include_router(scaffold_register_router, prefix="/api")
app.include_router(assembly_router, prefix="/api")
app.include_router(assembly_animations_router, prefix="/api")
app.include_router(assembly_belts_router, prefix="/api")
app.include_router(assembly_configs_router, prefix="/api")
app.include_router(assembly_connectors_router, prefix="/api")
app.include_router(assembly_frames_router, prefix="/api")
app.include_router(assembly_gears_router, prefix="/api")
app.include_router(assembly_history_router, prefix="/api")
app.include_router(assembly_geometry_router, prefix="/api")
app.include_router(assembly_groups_router, prefix="/api")
app.include_router(assembly_patterns_router, prefix="/api")
app.include_router(assembly_joints_router, prefix="/api")
app.include_router(assembly_linkers_router, prefix="/api")
app.include_router(assembly_loadouts_router, prefix="/api")
app.include_router(assembly_overhangs_router, prefix="/api")
app.include_router(assembly_polymerize_router, prefix="/api")
app.include_router(assembly_validation_router, prefix="/api")
app.include_router(design_readiness_router, prefix="/api")
app.include_router(assembly_workspace_router, prefix="/api")
app.include_router(assembly_edit_context_router, prefix="/api")
app.include_router(assembly_source_update_router, prefix="/api")
app.include_router(presentations_router, prefix="/api")
app.include_router(jobs_router, prefix="/api")
app.include_router(md_router, prefix="/api")
app.include_router(md_metrics_router, prefix="/api")
app.include_router(md_thinning_router, prefix="/api")
app.include_router(md_plan_router, prefix="/api")
app.include_router(md_runtime_router, prefix="/api")
app.include_router(md_queue_router, prefix="/api")
app.include_router(oxdna_router, prefix="/api")
app.include_router(peg_setup_router, prefix="/api")
app.include_router(namd_peg_surfaces_router, prefix="/api")
app.include_router(namd_gold_router, prefix="/api")
app.include_router(namd_setup_presets_router, prefix="/api")
app.include_router(peg_qualification_router, prefix="/api")
app.include_router(lammps_router, prefix="/api")
app.include_router(mrdna_router, prefix="/api")
app.include_router(cando_router, prefix="/api")
app.include_router(cando_autorefine_router, prefix="/api")
app.include_router(snupi_router, prefix="/api")
app.include_router(solver_cluster_router, prefix="/api")
app.include_router(blade_router, prefix="/api")
app.include_router(exp_router, prefix="/api")
app.include_router(oxdna_live_router, prefix="/api")
app.include_router(autorefine_router, prefix="/api")
app.include_router(oxdna_metrics_router, prefix="/api")
app.include_router(shape_metrics_router, prefix="/api")
app.include_router(system_router, prefix="/api")
app.include_router(benchmark_router, prefix="/api")
app.include_router(engines_router, prefix="/api")
app.include_router(primitives_router, prefix="/api")
app.include_router(fs_router, prefix="/api")
app.include_router(protein_router, prefix="/api")
app.include_router(part_inputs_router, prefix="/api")
app.include_router(part_recipe_recovery_router, prefix="/api")
app.include_router(photoproducts_router, prefix="/api")
app.include_router(nanoparticles_router, prefix="/api")
from backend.api.routes_em_analysis import router as em_analysis_router
app.include_router(em_analysis_router, prefix="/api")
from backend.api.routes_optix_export import router as optix_export_router
app.include_router(optix_export_router, prefix="/api")
from backend.api.routes_video_jobs import router as video_jobs_router
app.include_router(video_jobs_router, prefix="/api")
from backend.api.routes_nanoparticle_attachment import router as nanoparticle_attachment_router
app.include_router(nanoparticle_attachment_router, prefix="/api")
from backend.api.routes_history_conversion import router as history_conversion_router
app.include_router(history_conversion_router, prefix="/api")
app.include_router(project_collaboration_router, prefix="/api")
from backend.api.routes_image_evaluation import router as image_evaluation_router
app.include_router(image_evaluation_router, prefix="/api")
from backend.api.routes_origami_relax import router as origami_relax_router
app.include_router(origami_relax_router, prefix="/api")
app.include_router(ws_router)  # WebSocket routes have no /api prefix
app.include_router(library_open_router, prefix="/api")


@app.get("/", include_in_schema=False)
def root():
    """Serve the installed frontend; earlier routes precede the static mount."""
    index = os.path.join(_frontend_dist, "index.html")
    if os.path.isfile(index):
        return FileResponse(index)
    return RedirectResponse("http://localhost:5173")


@app.get("/cadnano", include_in_schema=False)
def cadnano_editor():
    """Serve the cadnano 2D editor.

    In production, serves the built cadnano-editor.html from the Vite dist.
    In dev mode, redirects to the Vite dev server URL.
    """
    editor_html = os.path.join(_frontend_dist, "cadnano-editor.html")
    if os.path.isfile(editor_html):
        return FileResponse(editor_html)
    # Dev mode — Vite serves multi-page entries by filename
    return RedirectResponse("http://localhost:5173/cadnano-editor.html")


# Serve the existing publication catalog in both Vite development and production.
# Its archived assets live behind a symlink; mount that resolved directory separately
# so StaticFiles can keep its normal path-containment checks for both roots.
_origami_repo = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "..", "experiments", "origami_publication_catalog",
))
if os.path.isdir(_origami_repo):
    _origami_assets = os.path.realpath(os.path.join(_origami_repo, "assets"))
    if os.path.isdir(_origami_assets):
        app.mount("/api/all-origami-repo/assets", StaticFiles(directory=_origami_assets), name="all-origami-assets")
    app.mount("/api/all-origami-repo", StaticFiles(directory=_origami_repo, html=True), name="all-origami-repo")

# Serve the built Vite frontend if present (production mode).
_frontend_dist = os.environ.get("NADOC_FRONTEND_DIST") or os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.isdir(_frontend_dist):
    app.mount("/", StaticFiles(directory=_frontend_dist, html=True), name="frontend")
