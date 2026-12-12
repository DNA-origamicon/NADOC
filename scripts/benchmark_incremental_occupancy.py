"""Compare scoped occupancy updates with native reads; no molecular authoring."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
from time import perf_counter_ns
from types import SimpleNamespace as NS

from backend.core.incremental_occupancy import OccupancyIndex
from backend.core.occupancy import occupancy_conflicts, _occupancy_conflicts
from backend.core.topology_check_cache import clear


def strand(identity, end=20):
    return NS(id=str(identity), is_reference=False, domains=[NS(
        helix_id=str(identity), start_bp=0, end_bp=end, direction='FORWARD')])


def measure(call, repetitions):
    samples = []
    for _ in range(repetitions):
        started = perf_counter_ns()
        call()
        samples.append((perf_counter_ns() - started) / 1e6)
    ordered = sorted(samples)
    return dict(samples=repetitions, median_ms=statistics.median(samples),
                p95_ms=ordered[int(.95 * (len(ordered) - 1))], maximum_ms=max(samples))


def benchmark(size):
    clear()
    design = NS(strands=[strand(i) for i in range(size)])
    started = perf_counter_ns()
    index = OccupancyIndex(design.strands)
    setup = (perf_counter_ns() - started) / 1e6
    revision = 0
    def local():
        nonlocal revision
        value = strand(0, 20 + revision % 2)
        index.update([value], expected_revision=revision)
        revision += 1
        design.strands[0] = value
        assert index.conflicts() == ([], 0)
    incremental = measure(local, 200)
    assert index.conflicts() == _occupancy_conflicts(design)
    native = measure(lambda: _occupancy_conflicts(design), 3)
    occupancy_conflicts(design)  # distinguish warm key-construction cost
    cached = measure(lambda: occupancy_conflicts(design), 5)
    clear()
    return dict(strands=size, changed_strands=1, changed_lanes=1, initialization_ms=setup,
                incremental=incremental, native_full_sweep=native, native_warm_cache=cached)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    args = parser.parse_args()
    source = Path('backend/core/incremental_occupancy.py')
    record = dict(stage='02-incremental-occupancy', timestamp=datetime.now(timezone.utc).isoformat(),
                  scope='synthetic validation projections, not native app timing or authored structures',
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  python=platform.python_version(), platform=platform.platform(),
                  measurements=[benchmark(n) for n in (100, 10000, 100000)])
    args.log.parent.mkdir(parents=True, exist_ok=True)
    with args.log.open('a') as stream:
        stream.write(json.dumps(record, sort_keys=True) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
