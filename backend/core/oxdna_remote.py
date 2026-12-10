"""Submission adapters for prepared oxDNA jobs on Alpine and RunPod."""

from __future__ import annotations

import asyncio
import os
import re
import shlex
import tarfile
import tempfile
from pathlib import Path

from backend.core.oxdna_job import OxdnaJob, OxdnaStatus

_RUNPOD_TASKS: dict[str, asyncio.Task] = {}
_SUBMITTING = set()


async def _put_text(conn, text: str, remote_path: str) -> None:
    fd, name = tempfile.mkstemp(prefix="nadoc-oxdna-remote-", suffix=".txt")
    os.close(fd)
    path = Path(name)
    try:
        path.write_text(text)
        await conn.sftp_put(str(path), remote_path)
    finally:
        path.unlink(missing_ok=True)


def _alpine_script(job: OxdnaJob, specs, remote: str, engine: str, resources: dict,
                   modules: list[str]) -> str:
    q = shlex.quote
    lines = [
        "#!/bin/bash", f"#SBATCH --job-name=nadoc_oxdna_{job.job_id[:8]}",
        f"#SBATCH --partition={resources['partition']}",
        *([f"#SBATCH --qos={resources['qos']}"] if resources.get("qos") else []),
        *([f"#SBATCH --account={resources['account']}"] if resources.get("account") else []),
        f"#SBATCH --time={resources['walltime']}",
        "#SBATCH --nodes=1",
        "#SBATCH --ntasks=1",
        f"#SBATCH --cpus-per-task={resources['cores']}",
        f"#SBATCH --mem={resources['mem_gb']}G",
        f"#SBATCH --output={remote}/slurm_%j.out",
    ]
    if resources.get("gpus", 0):
        gres = resources.get("gres") or f"gpu:{resources['gpus']}"
        lines.append(f"#SBATCH --gres={gres}")
    lines += ["", "set -eo pipefail", "source /etc/profile", "module purge"]
    if modules:
        lines.append("module load " + " ".join(map(shlex.quote, modules)))
    lines += [f"export LD_LIBRARY_PATH={q(str(Path(engine).parent.parent / 'lib'))}:${{LD_LIBRARY_PATH:-}}",
              f"cd {q(remote)}", "echo running > nadoc_status"]
    for idx, spec in enumerate(specs):
        seed = "conf.dat" if idx == 0 else f"{specs[idx - 1].name}/last_conf.dat"
        lines += [f"test -s {q(seed)}", f"echo stage:{spec.name} > nadoc_status",
                  f"(cd {q(spec.name)} && {q(engine)} input.txt) > {q(spec.name + '/stdout.log')} 2> {q(spec.name + '/stderr.log')}"]
    lines += ["echo completed > nadoc_status"]
    return "\n".join(lines) + "\n"


async def submit_alpine(job: OxdnaJob, workspace: Path, specs) -> None:
    key = (str(Path(workspace).resolve()), job.job_id)
    if key in _SUBMITTING or job.slurm_job_id or (job.remote_state or {}).get("submission_uncertain"):
        raise ValueError("Cluster submission already owns this job; wait for its receipt")
    _SUBMITTING.add(key)
    try:
        job.status = OxdnaStatus.preparing
        job.save(workspace)
        await _submit_alpine(job, workspace, specs)
    finally:
        _SUBMITTING.discard(key)


async def _submit_alpine(job: OxdnaJob, workspace: Path, specs) -> None:
    """Use the already-authenticated singleton connection; never reconnect here."""
    from backend.core import cluster_config, cluster_oxdna_build
    from backend.core.runpod_oxdna import stage_inputs

    from backend.core.cluster_sessions import manager_for_job
    conn = manager_for_job(job)
    label = (job.cluster_name or "alpine").title()
    if not conn.is_connected():
        raise RuntimeError(f"Not connected to {label} — sign in once in the wizard.")
    profile = cluster_config.load_profiles(workspace).get(job.cluster_name or "alpine")
    if profile is None:
        raise RuntimeError(f"Unknown cluster profile {job.cluster_name!r}")
    partition = profile.partition(job.partition or profile.default_partition)
    if partition is None:
        raise RuntimeError(f"Unknown {label} partition {job.partition!r}")
    from backend.core.oxdna_resources import cluster_defaults
    defaults = cluster_defaults(profile, partition.name, (job.requested_resources or {}).get("gres_type"))
    resources = {**defaults, **(job.requested_resources or {})}
    if profile.name == "delta":
        from backend.core.delta_execution import validate_launch
        profile = await validate_launch(conn, profile, resources)
        resources.pop("gres", None)
    build_dir = cluster_oxdna_build.build_dir_for(profile, conn.user, "oxdna-adaptive")
    engine = f"{build_dir}/install/bin/oxDNA"
    if any(spec.parfile for spec in specs):
        marker = f"{build_dir}/install/bussi-rigid-dofs"
        checked = await conn.run(f"test \"$(cat {shlex.quote(marker)} 2>/dev/null)\" = v1")
        if checked.rc:
            raise RuntimeError(
                f"The {label} oxDNA installation needs the protein thermostat fix. "
                "Rebuild oxDNA in MD Engines before submitting protein-DNA jobs."
            )
    if any(spec.parfile and spec.backend == "CUDA" and spec.sim_type == "MD" for spec in specs):
        marker = f"{build_dir}/install/bussi-cuda-rng"
        checked = await conn.run(f"test \"$(cat {shlex.quote(marker)} 2>/dev/null)\" = v1")
        if checked.rc:
            raise RuntimeError(f"Rebuild {label} oxDNA in MD Engines for the validated CUDA Bussi initialization.")
    marker = f"{build_dir}/install/physics-corrections"
    checked = await conn.run(f"test \"$(cat {shlex.quote(marker)} 2>/dev/null)\" = v3")
    if checked.rc:
        raise RuntimeError(f"The {label} oxDNA installation is missing the required physics corrections (v3). "
                           f"Update the {label} engine before retrying Submit; the prepared job is retained.")
    paths = cluster_config.resolve_paths(profile, conn.user, job.job_id)
    remote = paths["scratch_dir"]
    job.remote_scratch_dir = remote
    job.resources = resources
    job.save(workspace)
    await conn.mkdir_p(remote)
    job_dir = job.job_dir(workspace)
    fd, archive_name = tempfile.mkstemp(prefix="nadoc-oxdna-alpine-", suffix=".tar.gz")
    os.close(fd)
    archive = Path(archive_name)
    try:
        with tarfile.open(archive, "w:gz", compresslevel=1) as bundle:
            for path in job_dir.iterdir():
                if path.is_file() and not path.name.startswith("job.json"):
                    bundle.add(path, arcname=path.name, recursive=False)
        await conn.sftp_put(str(archive), f"{remote}/prepared.tar.gz")
    finally:
        archive.unlink(missing_ok=True)
    result = await conn.run(f"cd {shlex.quote(remote)} && tar xzf prepared.tar.gz && rm prepared.tar.gz")
    if result.rc != 0:
        raise RuntimeError((result.stderr or result.stdout)[-800:])
    for relative, content in stage_inputs(job_dir, specs, remote).items():
        await _put_text(conn, content, f"{remote}/{relative}")
    script = _alpine_script(job, specs, remote, engine, resources,
                             (["gcc-native/14", "cuda/13.2"] if profile.name == "delta" else profile.modules_for(partition.kind == "gpu")))
    await _put_text(conn, script, f"{remote}/submit.sbatch")
    checked = await conn.run(f"cd {shlex.quote(remote)} && sbatch --test-only submit.sbatch")
    if checked.rc:
        raise RuntimeError(checked.stderr or checked.stdout or "Scheduler rejected the allocation")
    job.remote_scratch_dir = remote
    job.resources = resources
    job.remote_state = {"submission_uncertain": True}
    job.save(workspace)
    submitted = await conn.run(f"cd {shlex.quote(remote)} && bash -o pipefail -c 'sbatch submit.sbatch | tee submission.id'")
    match = re.search(r"Submitted batch job (\d+)", submitted.stdout or "")
    if not match:
        raise RuntimeError((submitted.stderr or submitted.stdout or "sbatch failed")[-800:])
    job.remote_state = {"scheduler_state": "PENDING"}
    job.slurm_job_id = match.group(1)
    job.remote_scratch_dir = remote
    job.resources = resources
    job.status = OxdnaStatus.queued
    job.error = None
    job.save(workspace)


def start_runpod(job: OxdnaJob, workspace: Path, specs) -> None:
    from backend.api import routes_runpod
    if not routes_runpod._SESSION.is_connected():  # noqa: SLF001
        raise RuntimeError("Not connected to RunPod — connect in the wizard first.")
    if not job.runpod_volume_id and not routes_runpod._SESSION.network_volume_id:  # noqa: SLF001
        raise RuntimeError("Choose a RunPod network volume first.")
    if not job.runpod_gpu_key or not job.runpod_quoted_rate_usd_per_hour:
        raise RuntimeError("Choose an available RunPod GPU with a live price quote.")
    job.runpod_volume_id = job.runpod_volume_id or routes_runpod._SESSION.network_volume_id
    job.remote_state = {**(job.remote_state or {}), "submission_in_progress": True}
    job.status = OxdnaStatus.preparing
    job.error = None
    job.save(workspace)
    task = asyncio.create_task(_runpod(job.job_id, workspace, specs), name=f"oxdna-runpod-{job.job_id}")
    _RUNPOD_TASKS[job.job_id] = task
    task.add_done_callback(lambda _task: _RUNPOD_TASKS.pop(job.job_id, None))


def stop_runpod(job_id):
    task = _RUNPOD_TASKS.get(job_id)
    if task is None or task.done():
        return False
    task.get_loop().call_soon_threadsafe(task.cancel)
    return True


async def _runpod(job_id: str, workspace: Path, specs) -> None:
    from backend.api import routes_runpod
    from backend.core.runpod_oxdna import CampaignLedger, run_prepared_job_on_pod, target_for_gpu
    job = OxdnaJob.load(job_id, workspace)
    session = routes_runpod._SESSION  # noqa: SLF001
    try:
        def pod_created(pod_id: str, _rate: float) -> None:
            live = OxdnaJob.load(job_id, workspace)
            live.runpod_pod_id = pod_id
            live.status = OxdnaStatus.running
            live.remote_scratch_dir = f"/workspace/nadoc_oxdna/jobs/{job_id}"
            live.remote_state = {**(live.remote_state or {}), "allocation_received": True, "submission_uncertain": False, "submission_in_progress": False, "network_volume_id": job.runpod_volume_id or session.network_volume_id}
            live.save(workspace)
        from backend.core.runpod_volume_stock import require_job_capacity
        await require_job_capacity(session.require(), job)
        job.remote_state = {**(job.remote_state or {}), "submission_uncertain": True}
        job.save(workspace)
        await run_prepared_job_on_pod(
            client=session.require(), network_volume_id=job.runpod_volume_id or session.network_volume_id,
            target=target_for_gpu(job.runpod_gpu_key),
            quoted_rate_usd_per_hour=job.runpod_quoted_rate_usd_per_hour,
            ledger=CampaignLedger(job.job_dir(workspace) / "runpod_spend.json",
                                  cap_usd=job.runpod_budget_usd or 5.0),
            job_id=job_id, job_dir=job.job_dir(workspace), specs=specs,
            patch_path=Path(__file__).resolve().parents[2] / "tools/oxdna_memory/adaptive-neighbor-lists.patch",
            result_dir=job.job_dir(workspace), on_pod_created=pod_created,
        )
        job = OxdnaJob.load(job_id, workspace)
        job.status = OxdnaStatus.completed
        job.runpod_pod_id = None
        job.runpod_final_cost_usd = CampaignLedger(job.job_dir(workspace) / "runpod_spend.json").spent_usd()
        for stage in job.stages:
            stage.status = "done"
        job.current_stage_idx = len(job.stages)
        job.save(workspace)
    except asyncio.CancelledError:
        job = OxdnaJob.load(job_id, workspace)
        job.status = OxdnaStatus.stopped
        job.remote_state = {**(job.remote_state or {}), "submission_in_progress": False}
        job.error = "RunPod submission or execution cancelled."
        job.runpod_pod_id = None
        job.save(workspace)
        raise
    except Exception as exc:
        job = OxdnaJob.load(job_id, workspace)
        from backend.core.oxdna_job_workflow import submission_failed
        from backend.core.runpod_api import RunpodCapacityError
        if isinstance(exc, RunpodCapacityError):
            job.remote_state = {**(job.remote_state or {}), "submission_uncertain": False}
        submission_failed(job, exc)
        job.runpod_pod_id = None
        job.save(workspace)
