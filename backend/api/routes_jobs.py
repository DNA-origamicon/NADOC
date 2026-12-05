"""Cross-engine job summary routes (MD + oxDNA) for the welcome screen.

The welcome / library panel lists design files but is not tied to either the MD
(NAMD) or oxDNA job panels (those live in the editor).  To show a per-file
"this design is simulating" spinner + ETA, and to warn before launching a
second job, it needs ONE cheap query spanning both engines.

Route summary
─────────────
GET /api/jobs/active   every currently-busy (running/preparing) MD or oxDNA job,
                       with its design source path + a best-effort ETA in seconds.
"""

from __future__ import annotations

from backend.api.startup_cache import coalesce_job_reads

import importlib
import json
import logging
import os
import time as _time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from backend.api.assembly import _WORKSPACE_DIR

logger = logging.getLogger(__name__)

router = APIRouter(tags=["jobs"])

# "Busy" = actively consuming the machine (the spinner / concurrency-guard states).
# Queued jobs are waiting their turn and are intentionally NOT counted as running.
_BUSY = {"running", "preparing"}

# A remote (RunPod) job's status in our local index is only a launch RECORD — the local
# app has no lifecycle poller for CLI-launched pod jobs (unlike Alpine's Slurm poll), so a
# killed launcher leaves the job wedged at "running" forever. The authoritative liveness
# signal is RunPod itself: pods are named ``nadoc-<design>-<job_id>``, so a job is genuinely
# running iff its id is a substring of a live pod's name. Cache it briefly so a
# frequently-polled /jobs/active doesn't hammer the API.
_REMOTE_POD_CACHE: dict = {"t": -1e9, "names": None}
_REMOTE_POD_TTL_S = 30.0


def _activity_source_path(job, ws: Path) -> str | None:
    """Workspace source path used to attach an active job to its welcome-screen row.

    Current launchers persist ``design_source_path`` for parts and assemblies. Older
    assembly launchers flattened the assembly into a transient Design and stored null,
    leaving a live job impossible to associate with its ``.nass`` row. Recover only
    definitive flattened snapshots and only on a unique assembly-name match, avoiding a
    guess when two folders contain assemblies with the same display name.
    """
    source = getattr(job, "design_source_path", None)
    if source:
        # Library rows use workspace-relative paths. API-created jobs may store
        # absolute paths, including the physical target of a workspace symlink.
        # Only relativize paths actually inside this workspace; basename matching
        # would wrongly attach external jobs or same-named files in other folders.
        path = Path(source)
        if path.is_absolute():
            try:
                return path.resolve().relative_to(ws.resolve()).as_posix()
            except (ValueError, OSError):
                pass
        return source
    project_id = str(getattr(job, "project_id", "") or "")
    if not project_id.startswith("flat_"):
        try:
            snapshot = json.loads((job.job_dir(ws) / "design.json").read_text())
            project_id = str(snapshot.get("id") or "")
        except (OSError, ValueError, TypeError):
            return None
    if not project_id.startswith("flat_"):
        return None
    wanted = str(getattr(job, "design_name", "") or "")
    matches: list[str] = []
    try:
        for path in ws.rglob("*.nass"):
            rel = path.relative_to(ws)
            if any(part.startswith((".", "__")) for part in rel.parts):
                continue
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                continue
            if str((payload.get("metadata") or {}).get("name") or "") == wanted:
                matches.append(str(rel).replace("\\", "/"))
                if len(matches) > 1:
                    return None
    except OSError:
        return None
    return matches[0] if len(matches) == 1 else None


def _live_remote_pod_names() -> "set[str] | None":
    """Best-effort names of live RunPod pods. ``None`` when undeterminable (no API key /
    RunPod unreachable) — callers MUST fail-open and leave the job's status untouched then,
    never hide a job we simply couldn't verify."""
    now = _time.monotonic()
    if (
        _REMOTE_POD_CACHE["names"] is not None
        and now - _REMOTE_POD_CACHE["t"] < _REMOTE_POD_TTL_S
    ):
        return _REMOTE_POD_CACHE["names"]
    key = os.environ.get("RUNPOD_API_KEY")
    if not key:
        kp = Path.home() / ".runpod_key"
        key = kp.read_text().strip() if kp.exists() else None
    if not key:
        return None
    try:
        import asyncio  # noqa: PLC0415
        from backend.core.runpod_api import RunpodClient  # noqa: PLC0415

        async def _names() -> set[str]:
            client = RunpodClient(key)
            try:
                pods = await asyncio.wait_for(client.list_pods(), timeout=10)
            finally:
                await client.aclose()
            # The persisted pod id is authoritative.  Names are only a compatibility
            # fallback for old job records created before the id was saved reliably.
            # Matching names alone falsely orphaned live jobs when RunPod omitted or
            # truncated a display name in a list response.
            identifiers: set[str] = set()
            for p in pods:
                if p.is_destroyed:
                    continue
                identifiers.add(p.id)
                name = str((p.raw or {}).get("name") or "")
                if name:
                    identifiers.add(name)
            return identifiers

        names = asyncio.run(_names())
    except Exception:  # noqa: BLE001 — any failure → undeterminable → fail-open
        return None
    _REMOTE_POD_CACHE.update(t=now, names=names)
    return names


def _md_eta_seconds(job, ws: Path) -> Optional[float]:
    """Best-effort seconds-remaining for a running NAMD job: the steps left in this
    segment plus every later segment, at the log's measured step cost.  ``None`` when the
    run has not timed any steps yet.

    Shares :mod:`backend.core.namd_metrics` with the master progress bar
    (``routes_md._namd_live_progress``) so the two never quote different numbers.  It
    used to derive the rate from ns/day + the conf's ``timestep`` and take the step from
    ``parse_namd_log``, which read the WHOLE growing log and — on a production conf that
    prints ~400 ENERGY frames — reported nothing for the first ~8 minutes and a stale
    step thereafter.
    """
    try:
        if not (0 <= job.current_segment_idx < len(job.segments)):
            return None
        from backend.core.namd_metrics import (
            benchmark_s_per_step,
            eta_seconds,
            live_segment_step,
        )

        pkg = job.package_dir(ws)
        seg = job.segments[job.current_segment_idx]
        remaining = max(0, int(seg.steps) - int(live_segment_step(pkg, seg.name) or 0))
        remaining += sum(
            int(s.steps or 0) for s in job.segments[job.current_segment_idx + 1 :]
        )
        return eta_seconds(remaining, benchmark_s_per_step(pkg / f"{seg.name}.log"))
    except Exception:  # noqa: BLE001 — ETA is advisory; never fail the listing
        return None


def _oxdna_eta_seconds(job, ws: Path) -> Optional[float]:
    try:
        from backend.core.oxdna_runner import job_progress, load_stage_specs

        specs = load_stage_specs(job.job_dir(ws))
        return job_progress(job, ws, specs).get("eta_seconds")
    except Exception:  # noqa: BLE001
        return None


def _cluster_name(job) -> str | None:
    remote = getattr(job, "remote", None) or {}
    return getattr(job, "cluster_name", None) or remote.get("settings", {}).get("cluster_name")


def _md_accelerator_name(job, ws: Path) -> Optional[str]:
    """Human GPU name for a remote MD job, when its selected hardware is known."""
    target = getattr(job, "execution_target", "local")
    if target == "runpod":
        key = getattr(job, "runpod_gpu_key", None)
        if not key:
            return None
        try:
            from backend.core.runpod_select import CARDS

            return next((gpu.label for gpu in CARDS if gpu.key == key), key)
        except Exception:  # noqa: BLE001 — display metadata must not break activity
            return key
    if target == "alpine":
        partition = getattr(job, "partition", None)
        if not partition:
            return None
        try:
            from backend.core.cluster_config import get_profile

            profile = get_profile(_cluster_name(job) or "alpine", ws)
            return next(
                (p.gpu_model for p in profile.partitions if p.name == partition),
                None,
            ) or partition
        except Exception:  # noqa: BLE001 — display metadata must not break activity
            return partition
    return None


def _collect_active() -> list[dict]:
    ws = _WORKSPACE_DIR
    out: list[dict] = []

    # ── MD (NAMD) ────────────────────────────────────────────────────────────
    try:
        from backend.core.md_job import MdJob
        from backend.core.namd_runner import reconcile_job_status

        for j in MdJob.list_jobs(ws):
            # Activity summaries need no archive/output reconciliation for idle jobs.
            if j.status.value not in _BUSY:
                continue
            try:
                j = reconcile_job_status(j, ws)
            except Exception:  # noqa: BLE001
                pass
            if j.status.value not in _BUSY:
                continue
            # reconcile_job_status leaves REMOTE jobs untouched.  Alpine jobs have the Slurm
            # poller (md_executor.poll_remote_jobs); RUNPOD jobs launched from the CLI have NO
            # local lifecycle poller, so a killed launcher wedges them at "running" forever.
            # Verify a runpod job against RunPod itself: it is live only if the in-server
            # supervisor is running it OR a live pod carries its id — else it is orphaned →
            # mark terminal so the detector stops claiming a phantom job.  (Alpine untouched.)
            if getattr(j, "execution_target", "local") == "runpod":
                # A prepared RunPod job is intentionally queued with no pod until the user
                # clicks Submit to RunPod. Likewise, local package preparation precedes pod
                # creation. Absence of a pod is only an interruption signal AFTER launch.
                from backend.core.md_job import MdStatus

                pod_names = (
                    None
                    if j.status in {MdStatus.preparing, MdStatus.queued}
                    else _live_remote_pod_names()
                )
                if pod_names is not None:  # None => can't verify → keep
                    try:
                        from backend.core.runpod_supervisor import (
                            is_running as _rp_running,
                        )

                        supervised = _rp_running(j.job_id)
                    except Exception:  # noqa: BLE001
                        supervised = False
                    recorded_pod_live = bool(
                        getattr(j, "runpod_pod_id", None) in pod_names
                    )
                    legacy_name_live = any(j.job_id in ident for ident in pod_names)
                    if (
                        not supervised
                        and not recorded_pod_live
                        and not legacy_name_live
                    ):
                        try:
                            from backend.core.md_job import MdStatus

                            # A missing pod is not evidence that NAMD failed.  Ordinary
                            # causes include the dollar kill-switch, a spot reclaim, and
                            # a server restart in the narrow window before the supervisor
                            # persisted PAUSED.  The network-volume checkpoint survives
                            # all three, so preserve the truthful, recoverable state.
                            j.status = MdStatus.paused
                            j.resumable = True
                            j.error = (
                                "Remote pod is gone; progress on the network volume is "
                                "safe. Awaiting lifecycle attribution."
                            )
                            # Preserve the handle until routes_runpod can join it to the
                            # durable DELETE ledger and record external-vs-NADOC attribution.
                            j.runpod_last_pod_id = j.runpod_pod_id
                            j.runpod_pid = None
                            j.save(ws)
                        except Exception:  # noqa: BLE001
                            pass
                        continue
            out.append(
                {
                    "engine": "md",
                    "job_id": j.job_id,
                    "design_name": j.design_name,
                    "design_source_path": _activity_source_path(j, ws),
                    "status": j.status.value,
                    # Epoch seconds — lets the frontend break ties by most-recent job
                    # (e.g. defaulting the Simulate engine dropdown to the newest run).
                    "created_at": getattr(j, "created_at", None),
                    # "local" runs on this machine's GPU/CPU; "alpine" runs on the remote
                    # cluster and consumes no local resources — the concurrent-launch guard
                    # ignores remote jobs (they can't contend for the local GPU/disk).
                    "execution_target": getattr(j, "execution_target", "local"),
                    "cluster_name": _cluster_name(j),
                    "accelerator_name": _md_accelerator_name(j, ws),
                    "slurm_job_id": j.slurm_job_id,
                    "slurm_state": j.slurm_state,
                    "last_synced_at": (j.live_metrics or {}).get("retrieved_at"),
                    # NAMD always runs GPU-resident here, so a local MD job holds the GPU.
                    # The frontend guard only makes two GPU jobs block each other; a CPU-only
                    # run (a CPU-backend oxDNA job) may launch alongside it.
                    "resource_class": "gpu",
                    "eta_seconds": _md_eta_seconds(j, ws)
                    if j.status.value == "running"
                    else None,
                }
            )
    except Exception:  # noqa: BLE001
        logger.exception("active-jobs: failed to scan MD jobs")

    # ── oxDNA ────────────────────────────────────────────────────────────────
    try:
        from backend.core.oxdna_job import OxdnaJob
        from backend.core.oxdna_runner import reconcile_oxdna_status

        for j in OxdnaJob.list_jobs(ws):
            # Activity summaries need no archive/output reconciliation for idle jobs.
            if j.status.value not in _BUSY:
                continue
            try:
                j = reconcile_oxdna_status(j, ws)
            except Exception:  # noqa: BLE001
                pass
            if j.status.value not in _BUSY:
                continue
            out.append(
                {
                    "engine": "oxdna",
                    "job_id": j.job_id,
                    "design_name": j.design_name,
                    "design_source_path": _activity_source_path(j, ws),
                    "status": j.status.value,
                    "created_at": getattr(j, "created_at", None),
                    "execution_target": getattr(j, "execution_target", "local"),
                    "cluster_name": _cluster_name(j),
                    "accelerator_name": _md_accelerator_name(j, ws),
                    "slurm_job_id": getattr(j, "slurm_job_id", None),
                    "slurm_state": (getattr(j, "remote_state", None) or {}).get("scheduler_state"),
                    # A CUDA-backend oxDNA run holds the GPU; a CPU-backend run (e.g. an
                    # E-field study) uses only spare cores and can share the machine with a
                    # GPU job. The guard keys off this to decide what actually contends.
                    "resource_class": "gpu"
                    if getattr(j, "backend", "CUDA") == "CUDA"
                    else "cpu",
                    "eta_seconds": _oxdna_eta_seconds(j, ws)
                    if j.status.value == "running"
                    else None,
                }
            )
    except Exception:  # noqa: BLE001
        logger.exception("active-jobs: failed to scan oxDNA jobs")

    # ── LAMMPS · mrDNA · CanDo ────────────────────────────────────────────────
    # The three newer engines share the same job model (list_jobs + a status enum
    # + reconcile_*), so one loop covers them.  Resource class: LAMMPS (CPU-parallel
    # oxDNA) and CanDo (in-process FEM) run on the CPU; mrDNA drives ARBD on the GPU.
    # Solver cluster identity is nested in remote.settings. These engines do not
    # report a live ETA here; preserve their destination for the welcome badge.
    for engine, mod_job, mod_runner, cls_name, recon_name, res in (
        (
            "lammps",
            "lammps_job",
            "lammps_runner",
            "LammpsJob",
            "reconcile_lammps_status",
            "cpu",
        ),
        (
            "mrdna",
            "mrdna_job",
            "mrdna_runner",
            "MrdnaJob",
            "reconcile_mrdna_status",
            "gpu",
        ),
        (
            "cando",
            "cando_job",
            "cando_runner",
            "CandoJob",
            "reconcile_cando_status",
            "cpu",
        ),
        (
            "snupi",
            "snupi_job",
            "snupi_runner",
            "SnupiJob",
            "reconcile_snupi_status",
            "cpu",
        ),
    ):
        try:
            JobCls = getattr(
                importlib.import_module(f"backend.core.{mod_job}"), cls_name
            )
            reconcile = getattr(
                importlib.import_module(f"backend.core.{mod_runner}"), recon_name
            )
            for j in JobCls.list_jobs(ws):
                # Activity summaries need no archive/output reconciliation for idle jobs.
                if j.status.value not in _BUSY:
                    continue
                try:
                    j = reconcile(j, ws)
                except Exception:  # noqa: BLE001
                    pass
                if j.status.value not in _BUSY:
                    continue
                out.append(
                    {
                        "engine": engine,
                        "job_id": j.job_id,
                        "design_name": j.design_name,
                        "design_source_path": _activity_source_path(j, ws),
                        "status": j.status.value,
                        "created_at": getattr(j, "created_at", None),
                        "execution_target": getattr(j, "execution_target", "local"),
                        "cluster_name": _cluster_name(j),
                        "resource_class": res,
                        "eta_seconds": None,
                    }
                )
        except Exception:  # noqa: BLE001
            logger.exception("active-jobs: failed to scan %s jobs", engine)

    return out


@router.get("/jobs/active")
@coalesce_job_reads
async def list_active_jobs() -> dict:
    """Every currently busy (running/preparing) MD or oxDNA job across the workspace.

    Used by the welcome screen to draw a per-design activity spinner + ETA tooltip
    and to warn before launching a concurrent run.  Cheap enough to poll a few
    times a minute: it reconciles each job's status and reads at most one log per
    running job for the ETA.
    """
    jobs = await run_in_threadpool(_collect_active)
    return {
        "jobs": jobs,
        "count": len(jobs),
        "any_running": any(j["status"] == "running" for j in jobs),
    }
