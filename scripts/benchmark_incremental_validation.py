"""Dependency-ledger microbenchmark; no molecular model is created or edited.

Run through validation_guard.sh. Logs are append-only JSONL; every row identifies
its code, host, scope and sample distribution. This is not an in-app benchmark.
"""
import argparse
import hashlib
import json
import platform
import statistics
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter_ns

from backend.core.incremental_validation import ValidationLedger
from backend.core.part_dependencies import Dependencies, Resource


def benchmark(size, repetitions):
    ledger = ValidationLedger(0)
    resources = frozenset(Resource('strand', str(i)) for i in range(size))
    started = perf_counter_ns()
    ledger.advance(0, 1, Dependencies(writes=resources))
    preparation = (perf_counter_ns() - started) / 1e6
    reads = frozenset(Resource('strand', str(i)) for i in range(8))
    subject = Resource('strand', '0')
    write = Dependencies(writes=frozenset({Resource('strand', str(size - 1))}))
    capture = lambda: ledger.capture('benchmark-local-check', '1', subject, reads)
    ledger.publish(capture(), ())
    samples = []
    for i in range(repetitions):
        started = perf_counter_ns()
        ledger.advance(i + 1, i + 2, write)
        assert ledger.reuse(capture()) is not None
        samples.append((perf_counter_ns() - started) / 1e6)
    ordered = sorted(samples)
    return dict(resources=size, fixed_reads=8, fixed_writes=1, repetitions=repetitions,
                preparation_ms=preparation, median_ms=statistics.median(samples),
                p95_ms=ordered[int(.95 * (len(ordered) - 1))], maximum_ms=max(samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--repetitions', type=int, default=2000)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error('repetitions must be positive')
    source = Path('backend/core/incremental_validation.py')
    record = dict(stage='01-validation-ledger', timestamp=datetime.now(timezone.utc).isoformat(),
                  scope='pure dependency store; no app latency claim',
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  python=platform.python_version(), platform=platform.platform(),
                  measurements=[benchmark(n, args.repetitions) for n in (100, 10000, 100000)])
    args.log.parent.mkdir(parents=True, exist_ok=True)
    with args.log.open('a') as stream:
        stream.write(json.dumps(record, sort_keys=True) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
