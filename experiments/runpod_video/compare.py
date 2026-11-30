"""Compare matched local and hybrid pilot reports; no extrapolated gain presented as measured."""
import argparse
import json
from pathlib import Path
from statistics import mean


def compare(local, remote, cold_overhead_s=None):
    for key in ('config_sha256', 'source_sha256', 'width', 'height', 'settings'):
        if local[key] != remote[key]:
            raise ValueError(f'Incomparable experiment: {key} differs')
    if local['target'] != 'local' or remote['target'] not in ('runpod-hybrid', 'runpod-full'):
        raise ValueError('Expected local and RunPod reports')
    if len(local['rows']) != 3 or len(remote['rows']) != 3:
        raise ValueError('Expected exactly three completed frames per target')
    for a, b in zip(local['rows'], remote['rows'], strict=True):
        if a['animationTime'] != b['animationTime']:
            raise ValueError('Different animation frames')
    a = mean(row['frame_ms'] for row in local['rows'][1:])
    b = mean(row['frame_ms'] for row in remote['rows'][1:])
    result = {'warm_frame_local_ms': a, 'warm_frame_runpod_ms': b,
              'warm_speedup': a / b, 'warm_time_saved_percent': 100 * (1 - b / a),
              'three_frame_export_speedup': local['export_ms'] / remote['export_ms'],
              'note': 'Two warm frames only; pilot evidence, not a stable throughput estimate. Export includes evidence PNG capture.'}
    if cold_overhead_s is not None:
        if cold_overhead_s < 0:
            raise ValueError('Cold overhead must be nonnegative')
        result['estimated_break_even_frames'] = cold_overhead_s * 1000 / (a - b) if a > b else None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('local', type=Path)
    parser.add_argument('remote', type=Path)
    parser.add_argument('--cold-overhead-s', type=float, help='Measured extra provisioning/setup cost; excluded from steady-state frame timing')
    args = parser.parse_args()
    print(json.dumps(compare(json.loads(args.local.read_text()), json.loads(args.remote.read_text()), args.cold_overhead_s), indent=2))


if __name__ == '__main__':
    main()
