"""Read-only oxDNA planning; never construct explicit water or quote NAMD rates."""

from fastapi import HTTPException
from backend.core.oxdna_resources import PLANNING_NOTE, cluster_defaults


def system_size(job_id=None):
    if job_id:
        from backend.api.routes_oxdna import _workspace
        from backend.core.oxdna_job import OxdnaJob
        try:
            job = OxdnaJob.load(job_id, _workspace())
        except FileNotFoundError as exc:
            raise HTTPException(404, "oxDNA job not found") from exc
        try:
            with (job.job_dir(_workspace()) / "topology.top").open() as stream:
                count = int(stream.readline().split()[0])
            if count <= 0:
                raise ValueError("empty topology")
        except (OSError, ValueError, IndexError) as exc:
            raise HTTPException(400, "Prepared oxDNA topology is unavailable") from exc
        return {"n_particles": count, "size_source": "prepared topology"}
    from backend.api import state
    from backend.physics.oxdna_interface import _strand_nucleotide_order
    try:
        design = state.get_or_404().without_reference_geometry()
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        return {}
    return {"n_nucleotides": len(_strand_nucleotide_order(design)),
            "size_source": "design; additional particles determined during preparation"}


def slurm_preview(req, profile):
    try:
        resources = cluster_defaults(profile, req.partition, req.gres_type)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    from backend.api.oxdna_vram_preview import preview
    resources["vram_estimate"] = preview(req)
    resources["notes"] = [PLANNING_NOTE]
    return {"sized": True, "engine": "oxdna", **system_size(req.oxdna_job_id),
            "cluster_name": profile.name, "resources": resources,
            "available_qos": [{"name": q.name, "max_walltime_h": q.max_walltime_h}
                              for q in profile.qos_tiers_for_partition(resources["partition"])]}


async def runpod_preview(req):
    from backend.api import routes_runpod as routes
    from backend.api.routes_md_runtime import live_stock
    from backend.core import runpod_preflight
    from backend.core.oxdna_gpu_catalog import catalog

    from backend.api.oxdna_vram_preview import preview
    vram = preview(req)
    size = system_size(req.oxdna_job_id)
    stock = await live_stock(force=req.refresh_stock)
    volume = await routes._volume_info(routes._SESSION.network_volume_id)
    from backend.core.runpod_volume_stock import volume_stock
    stock = volume_stock(stock, volume)
    s3_ok, s3_detail = await routes._s3_preflight()
    pre = runpod_preflight.evaluate(
        connected=routes._SESSION.is_connected(),
        network_volume_id=routes._SESSION.network_volume_id,
        ssh_key_present=routes._ssh_key_present(), stock=stock,
        s3_transfer_ok=s3_ok, s3_transfer_detail=s3_detail, engine="oxdna")
    # Creating a prepared job does not reserve capacity. Recheck stock on Submit.
    pre.ok = all(c.ok for c in pre.checks if c.key != "gpu_stock")
    gpus = []
    for gpu in catalog(stock):
        entry = (stock or {}).get(gpu.key, {})
        gpus.append({"key": gpu.key, "label": gpu.label, "vram_gb": gpu.vram_mb / 1024,
                     "usd_per_hour": entry.get("on_demand") or gpu.usd_per_hour,
                     "live_price": bool(entry.get("on_demand")),
                     "available": runpod_preflight.in_stock(entry) if stock is not None else None,
                     "eligible": True,
                     "insufficient_reason": "",
                     "engine": "oxdna", "estimate_available": False, "vram_estimate": vram})
    balance = {"available": False, "reason": "not connected"}
    if routes._SESSION.api_key:
        balance = await runpod_preflight.fetch_balance(routes._SESSION.api_key)
    live_pods = []
    if routes._SESSION.is_connected():
        try:
            live_pods = [{"id": p.id, "status": p.desired_status, "cost_per_hr": p.cost_per_hr}
                         for p in await routes._SESSION.require().list_pods()]
        except Exception:
            routes.logger.warning("oxDNA preview: pod list unavailable", exc_info=True)
    return {"sized": True, "engine": "oxdna", **size,
            "connected": routes._SESSION.is_connected(), "gpus": gpus,
            "storage": None, "volume": volume, "balance": balance, "live_pods": live_pods,
            "preflight": pre.to_dict(), "note": PLANNING_NOTE + (
                f" Availability: {(volume or {}).get('data_center_id') or 'volume location unknown'}."
                " Capacity is rechecked on Submit; creating a job does not reserve hardware."),
            "budget": {"budget_usd": req.budget_usd, "estimated_usd": None, "over_budget": False}}
