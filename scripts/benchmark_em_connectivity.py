"""Read-only Plasmonic display benchmark: cold topology, reuse and HTTP encoding."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
import orjson
from fastapi.encoders import jsonable_encoder
from scipy.spatial import Delaunay

from backend.physics.em_analysis import analysis_geometry
from backend.physics.em_sampling import adaptive_grid
from backend.rendering.em_interpolation import _connectivity, encode_display_result


def legacy(result):
    points = np.asarray(result['sample_positions_nm'])
    cells = Delaunay(points).simplices
    vertices = points[cells]
    determinants = np.linalg.det(vertices[:, 1:] - vertices[:, :1])
    cells = cells[np.isfinite(determinants) & (determinants != 0)]
    assert len(np.unique(cells)) == len(points)
    return {**result, 'display_tetrahedra': cells.tolist()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--part', type=Path, default=Path('workspace/Plasmonic_test.nadoc'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = json.loads(args.part.read_text())
    particles = [dict(center_nm=[p['pose']['values'][i] for i in (3, 7, 11)],
                      diameter_nm=p['diameter_nm']) for p in raw['nanoparticles']]
    _, radii, _, _, centers, lower, upper, _ = analysis_geometry(particles)
    points, _, sampling = adaptive_grid(centers, radii, np.zeros_like(radii), lower, upper, 33)
    # Synthetic scalars are sufficient: topology must not depend on intensity.
    source = dict(sampling=sampling, sample_positions_nm=points.tolist(),
                  intensity=[1.]*len(points), outside=[True]*len(points))
    rows = []
    for repetition in range(4):
        for mode in (['legacy', 'compiled_transport'] if repetition % 2 else ['compiled_transport', 'legacy']):
            _connectivity.clear()
            start = perf_counter()
            if mode == 'legacy':
                result = legacy(source)
                topology = perf_counter() - start
                body = orjson.dumps(jsonable_encoder(result))
            else:
                body = encode_display_result(source)
            total = perf_counter() - start
            decoded = json.loads(body)
            if mode != 'legacy':
                topology = decoded['timing_seconds']['display_connectivity']
            digest = hashlib.sha256(np.asarray(decoded['display_tetrahedra'], dtype=np.int32).tobytes()).hexdigest()
            if mode != 'legacy':
                start = perf_counter()
                warm = encode_display_result(source)
                warm_total = perf_counter() - start
                warm_data = json.loads(warm)
                assert warm_data['display_connectivity']['cache_hit']
                assert warm_data['display_tetrahedra'] == decoded['display_tetrahedra']
            if repetition:
                rows.append(dict(mode=mode, topology_seconds=topology, total_seconds=total,
                                 connectivity_sha256=digest, response_bytes=len(body),
                                 **({'warm_total_seconds': warm_total,
                                     'warm_topology_seconds': warm_data['timing_seconds']['display_connectivity']}
                                    if mode != 'legacy' else {})))
    assert len({r['connectivity_sha256'] for r in rows}) == 1
    medians = {mode: {key: median(r[key] for r in rows if r['mode'] == mode)
                     for key in rows[next(i for i, r in enumerate(rows) if r['mode'] == mode)]
                     if key.endswith('_seconds')}
               for mode in ('legacy', 'compiled_transport')}
    report = dict(samples=len(points), tetrahedra=len(decoded['display_tetrahedra']),
                  cache_bytes=_connectivity.bytes, rows=rows, median_seconds=medians,
                  note='Topology unchanged; synthetic intensities; excludes solve, network and browser draw.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
