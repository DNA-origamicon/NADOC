"""Measure native revision-boundary bookkeeping, not edit or rendering latency."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
from time import perf_counter_ns

from backend.api import state
from backend.api.part_validation_state import ledger_for
from backend.core.part_dependencies import Dependencies, Resource


def benchmark(mode):
    session = state._DesignSession()
    if mode != 'no_evidence':
        ledger_for(session)
    changes = Dependencies(writes=frozenset({Resource('strand', 'changed')})) if mode == 'local' else None
    samples = []
    with state._lock:
        for _ in range(2000):
            start = perf_counter_ns()
            state._bump_revision(session, validation_changes=changes)
            samples.append((perf_counter_ns() - start) / 1e6)
    ordered = sorted(samples)
    return dict(mode=mode, samples=len(samples), median_ms=statistics.median(samples),
                p95_ms=ordered[int(.95 * (len(ordered) - 1))], maximum_ms=max(samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    args = parser.parse_args()
    files = ['backend/api/state.py', 'backend/api/part_validation_state.py',
             'backend/core/incremental_validation.py', 'backend/api/part_replacement_transaction.py',
             'backend/api/feature_recording.py']
    record = dict(stage='03-native-validation-evidence-ownership', timestamp=datetime.now(timezone.utc).isoformat(),
                  scope='native revision boundary only; no molecular document or app speedup claim',
                  source_sha256={f: hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files},
                  python=platform.python_version(), platform=platform.platform(),
                  measurements=[benchmark(mode) for mode in ('no_evidence', 'unknown', 'local')])
    args.log.parent.mkdir(parents=True, exist_ok=True)
    with args.log.open('a') as stream:
        stream.write(json.dumps(record, sort_keys=True) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
