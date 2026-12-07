"""Read-only Fine assembly EM + smooth-connectivity benchmark.

Run with the isolated EM interpreter, backend site-packages (orjson), and the
validation guard. Outputs numerical evidence only; never writes a structure.
"""
import argparse
import cProfile
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def optical_snapshot(path):
    raw = json.loads(path.read_text())
    particles = []
    for instance in raw['instances_v2']:
        transform = np.asarray(instance['t12']).reshape(3, 4)
        source = raw['sources'][instance['src_key']]
        revision = source.get('revision')
        if not revision:
            raise ValueError('Benchmark requires pinned part revisions; no current-file substitution.')
        for particle in revision.get('nanoparticles', []):
            if particle['kind'] != 'gold_nanosphere':
                raise ValueError('Benchmark supports gold spheres only.')
            center = np.asarray(particle['pose']['values']).reshape(4, 4)[:3, 3]
            particles.append(dict(id=instance['id'] + particle['id'],
                center_nm=(transform[:, :3] @ center + transform[:, 3]).tolist(),
                diameter_nm=particle['diameter_nm']))
    return dict(particles=particles, resolution=49, sampling='field_adaptive',
                shell={'model': 'none'}, wavelength_nm=520, polarization='parallel')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('assembly', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--first-tile', type=Path, help='Save only first numerical tile for connectivity microbenchmarks')
    parser.add_argument('--workers', type=int, choices=(1,2,3,4), default=1)
    parser.add_argument('--pipeline', action='store_true', help='Prepare smooth connectivity concurrently with sampling')
    parser.add_argument('--limit-tiles', type=int)
    args = parser.parse_args()
    from backend.physics.em_analysis import solve
    from backend.rendering.em_interpolation import with_display_tetrahedra
    if args.limit_tiles:
        from backend.physics import em_tiles
        original = em_tiles.field_tiles
        em_tiles.field_tiles = lambda *args: list(original(*args))[:args_limit]
        args_limit = args.limit_tiles
    payload = optical_snapshot(args.assembly)
    rows = []
    started = time.perf_counter()
    class FirstTileComplete(Exception):
        pass
    def sink(tile, index):
        if args.first_tile:
            boundary = tile['interpolation_boundary']
            np.savez(args.first_tile, points=np.concatenate([tile['sample_positions_nm'], boundary['positions_nm']]),
                     values=np.r_[tile['intensity'], boundary['intensity']],
                     outside=np.r_[tile['outside'], boundary['outside']])
            raise FirstTileComplete
        start = time.perf_counter()
        display = tile.pop('_prepared_display', None)
        if display is None:
            display = with_display_tetrahedra(tile, arrays=True)
        row = dict(index=index, samples=len(tile['intensity']),
                   tetrahedra=len(display['display_tetrahedra']), connectivity_seconds=tile.pop('_connectivity_seconds', time.perf_counter()-start))
        rows.append(row)
        print(json.dumps(row), flush=True)
    def prepare(tile, index):
        start = time.perf_counter()
        tile['_prepared_display'] = with_display_tetrahedra(tile, arrays=True, cache=False, triangulate=triangulate)
        tile['_connectivity_seconds'] = time.perf_counter()-start
        return tile
    profile = cProfile.Profile() if args.profile else None
    if profile:
        profile.enable()
    try:
        from backend.rendering.em_connectivity_pool import connectivity_workers
        with connectivity_workers(args.workers if args.pipeline else 1) as triangulate:
            result = solve(payload, arrays=True, tile_sink=sink, tile_workers=args.workers, tile_transform=prepare if args.pipeline else None)
    except FirstTileComplete:
        return
    finally:
        if profile:
            profile.disable()
            profile.dump_stats(args.profile)
    rows.sort(key=lambda row:row['index'])
    report = dict(tile_limit=args.limit_tiles, total_seconds=time.perf_counter()-started, tiles=rows,
                  connectivity_seconds=sum(row['connectivity_seconds'] for row in rows),
                  source_file_sha256=hashlib.sha256(args.assembly.read_bytes()).hexdigest(),
                  inputs=payload, result=result)
    args.output.write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ('total_seconds', 'connectivity_seconds')}))


if __name__ == '__main__':
    main()
