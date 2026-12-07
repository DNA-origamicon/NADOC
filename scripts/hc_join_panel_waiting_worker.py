"""Isolated batch scheduling adapter: wait for native allocation admission.

No reservation, geometry or solver rule is relaxed. The interactive native
guard remains nonblocking; this dedicated worker waits on transient forecast
contention before beginning the allocation. Rejected attempts hold no lease.
"""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.core.memory_budget import MemoryBudgetExceeded


def enter_when_available(reservation, enter, waits, *, sleep=time.sleep,
                         now=time.monotonic, timeout=900):
    started = now()
    attempts = 0
    while True:
        try:
            result = enter(reservation)
            if attempts:
                waits.append(dict(label=reservation.label, amount=reservation.amount,
                                  retries=attempts, waited_seconds=now()-started))
            return result
        except MemoryBudgetExceeded as exc:
            # Registry corruption/permissions and nonallocation policies still fail.
            # Only retry the guard's transient capacity rejection for this build.
            capacity = ('of additional RAM;' in str(exc)
                        and 'after active reservations and system reserve' in str(exc))
            if reservation.label != 'Atomistic model construction' or not capacity:
                raise
            if now()-started >= timeout:
                waits.append(dict(label=reservation.label, amount=reservation.amount,
                                  retries=attempts, waited_seconds=now()-started,
                                  error='Native allocation admission remained unavailable'))
                raise
            attempts += 1
            # Resource admission backoff inside an owned worker, no model polling.
            # The native acquisition is rechecked atomically every time.
            sleep(1)


def run(folder):
    from backend.core import memory_budget
    from scripts.benchmark_hc_join_full_panel import dump, worker
    original = memory_budget.Reservation.__enter__
    waits = []
    memory_budget.Reservation.__enter__ = lambda reservation: enter_when_available(
        reservation, original, waits)
    try:
        worker(folder)
    finally:
        memory_budget.Reservation.__enter__ = original
        dump(folder/'allocation-waits.json', dict(
            policy='Wait for unchanged native atomistic reservation; no guard bypass',
            waits=waits, total_wait_seconds=sum(r['waited_seconds'] for r in waits)))
        if (folder/'result.json').exists():
            result = json.loads((folder/'result.json').read_text())
            result['allocation_wait_seconds'] = sum(r['waited_seconds'] for r in waits)
            dump(folder/'result.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', type=Path, required=True)
    run(parser.parse_args().worker.resolve())
