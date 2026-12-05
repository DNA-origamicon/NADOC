"""Advisory canonical health analysis of an explicitly refreshed cluster frame."""
from dataclasses import asdict
import asyncio
import time


async def analyze_refreshed_frame(job, workspace, frame=None):
    from backend.core.md_health import run_health_check, append_health_jsonl
    marker = frame or job.live_frame or {}
    segment = marker.get('segment')
    if not segment:
        return None
    package = job.package_dir(workspace)
    result = await asyncio.to_thread(run_health_check, package, segment,
                                    job.name_stem, safe_back=0, per_frame=False)
    result.blocking = False  # Snapshot monitoring never approves a production checkpoint.
    await asyncio.to_thread(append_health_jsonl, package / 'output', segment, 'Refreshed cluster frame', result)
    return dict(schema=1, collected_at=time.time(), segment=segment,
                stage='Refreshed cluster frame', ready=not (result.not_ready or result.error),
                reason=result.error or ('Waiting for a frame' if result.not_ready else None),
                source='downloaded_cluster_frame', frame_step=marker.get('step'),
                health={k:v for k,v in asdict(result).items()
                        if k not in {'wc_per_frame', 'broken_bp_per_frame', 'charge_per_frame'}})
