"""Separate native field, convergence and display-connectivity timings.

Read-only optical snapshot; no structure is created. Run with the EM interpreter,
PYTHONPATH=. and OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=1 under validate-safe.
"""
import argparse
import json
import os
from pathlib import Path
import platform
from statistics import median
import time

import numpy as np

from backend.physics.em_analysis import solve
from backend.rendering.em_interpolation import _connectivity, with_display_tetrahedra


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--part', type=Path, default=Path('workspace/Plasmonic_test.nadoc'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--display-fixture', type=Path)
    args = parser.parse_args()
    raw = json.loads(args.part.read_text())
    particles = [dict(id=p['id'], center_nm=[p['pose']['values'][i] for i in (3, 7, 11)],
                      diameter_nm=p['diameter_nm']) for p in raw['nanoparticles']]
    payload = dict(particles=particles, resolution=33, sampling='adaptive',
                   wavelength_nm=520, polarization='parallel', compute_backend='cpu')
    rows = []
    reference = None
    max_difference = 0.
    # One warm-up per backend, then three alternating measured pairs.
    for repetition in range(4):
        for mode in (('off', 'required') if repetition % 2 == 0 else ('required', 'off')):
            os.environ['NADOC_EM_NATIVE'] = mode
            start = time.perf_counter()
            result = solve(payload, arrays=True)
            total = time.perf_counter() - start
            if reference is None:
                reference = result
            np.testing.assert_allclose(result['intensity'], reference['intensity'], rtol=1e-10, atol=1e-10)
            max_difference = max(max_difference, float(np.max(np.abs(result['intensity']-reference['intensity']))))
            np.testing.assert_array_equal(result['outside'], reference['outside'])
            np.testing.assert_array_equal(result['sample_positions_nm'], reference['sample_positions_nm'])
            assert result['multipole_order'] == reference['multipole_order']
            if repetition:
                rows.append(dict(mode=mode, total=total, **result['timing_seconds']))
    connectivity = []
    for _ in range(3):
        _connectivity.clear()
        start = time.perf_counter()
        display = with_display_tetrahedra(result)
        connectivity.append(time.perf_counter() - start)
    start = time.perf_counter()
    with_display_tetrahedra(result, arrays=True)
    reused_connectivity = time.perf_counter() - start
    medians = {mode: {key: median(row[key] for row in rows if row['mode'] == mode)
                      for key in ('total', 'preparation', 'convergence', 'field_grid')}
               for mode in ('off', 'required')}
    report = dict(platform=platform.platform(), cpu=platform.processor(), input=payload,
                  source_sha256=result['source_sha256'], rows=rows, median_seconds=medians,
                  speedup={k: medians['off'][k]/medians['required'][k] for k in medians['off']},
                  connectivity_seconds=connectivity, samples=len(result['intensity']),
                  reused_connectivity_seconds=reused_connectivity,
                  tetrahedra=len(display['display_tetrahedra']), order=result['multipole_order'],
                  max_intensity_difference=max_difference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2))
    if args.display_fixture:
        args.display_fixture.write_text(json.dumps(display, default=lambda x: x.tolist()))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
