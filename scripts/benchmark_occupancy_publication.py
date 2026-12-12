"""Measure the complete-projection migration adapter, not authored structures."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS

from backend.core.incremental_occupancy import OccupancyIndex
from backend.core.occupancy import _occupancy_conflicts
from scripts.benchmark_incremental_occupancy import measure, strand


def benchmark(size):
    values = [strand(i) for i in range(size)]
    index = OccupancyIndex(values)
    revision = 0
    def transaction():
        nonlocal revision
        values[0] = strand(0, 21 + revision)
        patch = index.prepare_complete(values, expected_revision=revision)
        assert index.preview_conflicts(patch) == ([], 0)
        index.commit(patch)
        revision += 1
    bridge = measure(transaction, 5)
    full = measure(lambda: _occupancy_conflicts(NS(strands=values)), 3)
    assert index.conflicts() == _occupancy_conflicts(NS(strands=values))
    return dict(strands=size, changed_strands=1, complete_projection_transaction=bridge, native_full_sweep=full)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, required=True)
    args = parser.parse_args()
    files = ['backend/core/incremental_occupancy.py', 'backend/api/part_occupancy_state.py',
             'backend/api/part_replacement_transaction.py', 'backend/api/state.py']
    result = dict(stage='07-occupancy-publication-projection', timestamp=datetime.now(timezone.utc).isoformat(),
                  scope='Synthetic interval projections; not in-app timing or molecular authoring',
                  limitations='Complete candidate comparison remains O(model); only affected interval sweeps are incremental',
                  source_sha256={f: hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files},
                  measurements=[benchmark(size) for size in (100, 10000, 100000)])
    with args.log.open('a') as output:
        output.write(json.dumps(result, sort_keys=True) + '\n')
    print(json.dumps(result, indent=2))
