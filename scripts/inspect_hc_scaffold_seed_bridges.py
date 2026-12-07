"""Read-only tracing of native bridge inputs before/after HC Autoscaffold."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import benchmark_join_honeycomb as base
from scripts.study_hc_scaffold_geometry import replay_routed


def worker(case, folder):
    import numpy as np
    from unittest.mock import patch
    from backend.api import headless_build as hb
    from backend.core.atomistic import build_atomistic_model
    from backend.core import corner_seam_bridge_math as bridge
    from backend.core.corner_seam_cache import clear_fit_cache
    from scripts.benchmark_join_honeycomb_routing import replay_join
    from experiments.hc_scaffold_candidates import identity
    traces = []
    native = bridge.minimize_bridge
    def observe(atoms, source, destination):
        ids = list(dict.fromkeys([*source.values(), *destination.values()]))
        members = [identity(atoms[i]) for i in ids]
        before = np.array([[atoms[i].x, atoms[i].y, atoms[i].z] for i in ids])
        value = native(atoms, source, destination)
        after = np.array([[atoms[i].x, atoms[i].y, atoms[i].z] for i in ids])
        traces.append((members, before, after))
        return value
    with hb.scratch_session('HONEYCOMB'):
        before, after = replay_join(case), replay_routed(case)
        with patch.object(bridge, 'minimize_bridge', observe):
            clear_fit_cache(); build_atomistic_model(before)
            first = traces[:]; traces.clear()
            clear_fit_cache(); build_atomistic_model(after)
        assert len(first) == len(traces)
        rows = []
        for index, (old, new) in enumerate(zip(first, traces)):
            assert old[0] == new[0]
            input_delta = np.linalg.norm(old[1]-new[1], axis=1)
            output_delta = np.linalg.norm(old[2]-new[2], axis=1)
            rows.append(dict(index=index, identity_order_equal=True,
                input_max_delta_nm=float(input_delta.max(initial=0)),
                output_max_delta_nm=float(output_delta.max(initial=0)),
                identities=old[0], before_input=old[1].tolist(), after_input=new[1].tolist(),
                before_output=old[2].tolist(), after_output=new[2].tolist()))
        base.dump(folder / 'result.json', dict(case=case, status='observed',
            label='Read-only observation of unchanged native before/after Autoscaffold geometry', bridges=rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=Path('.development-artifacts/join-honeycomb-routing-ab'))
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/join-honeycomb-routing-seeds'))
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--timeout', type=float, default=180)
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(json.loads((args.worker / 'case.json').read_text()), args.worker)
    else:
        cases = [c for c in json.loads((args.input / 'comparison.json').read_text())['cases']
                 if c['id'] in ('grid-a120-bp48-d0.5', 'intermediate-a75-d1')]
        base.run(args, cases=cases, worker_script=Path(__file__).resolve())


if __name__ == '__main__':
    main()
