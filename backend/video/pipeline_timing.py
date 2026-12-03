"""Wall-clock throughput includes producer waits and checkpoint transfer time."""
import math


def observe_pipeline(job, receipt):
    count = receipt.get('completed_frames', 0)
    stamp = receipt.get('updated_at')
    if not receipt.get('streaming') or not isinstance(count, int) or count < 1:
        return {}
    if not isinstance(stamp, (float, int)) or not math.isfinite(stamp):
        return {}
    baseline = job.get('pipeline_baseline')
    if not baseline or count < baseline['frames'] or stamp < baseline['time']:
        return {'pipeline_baseline': {'frames': count, 'time': stamp},
                'pipeline_frame_seconds': 0, 'pipeline_measured_frames': 0}
    delta = count - baseline['frames']
    if delta < 5 or stamp <= baseline['time']:
        return {}
    seconds = (stamp - baseline['time']) / delta
    return {'pipeline_frame_seconds': seconds, 'pipeline_measured_frames': delta}
