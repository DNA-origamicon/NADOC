"""Isolated cancellable tiled snapshot worker. Progress and archives are derived data."""
import contextlib
import json
import sys
import time
import shutil
import os
from threading import Lock
import numpy as np
from pathlib import Path

from backend.physics.em_volume_archive import VolumeArchive, _replace, _json


def main():
    destination = Path(sys.argv[1])
    archive = VolumeArchive(destination / 'tiles')
    last = 0.
    progress_lock = Lock()
    def write_progress(**entry):
        nonlocal last
        now = time.monotonic()
        if now - last < .25 and entry.get('completed') != entry.get('total'):
            return
        last = now
        _replace(destination / 'progress.json', lambda f: f.write(_json(entry)))
    def progress(**entry):
        with progress_lock:
            write_progress(**entry)
    def prepare(tile, index):
        if tile['sampling'].get('layout') != 'octree':
            return tile
        from backend.rendering.em_interpolation import with_display_tetrahedra
        progress(stage=f'Smooth interpolation · tile {index + 1}')
        tile['_smooth_connectivity'] = with_display_tetrahedra(tile, arrays=True, cache=False, triangulate=triangulate)['display_tetrahedra']
        return tile
    def save(tile, index):
        needed = tile['intensity'].size * 128 + 64 * 1024**2
        if shutil.disk_usage(destination).free < needed:
            raise ValueError('Insufficient scratch storage for the next EM tile. No incomplete map was published.')
        connectivity = tile.pop('_smooth_connectivity', None)
        if connectivity is not None:
            _replace(destination / f'smooth-{index:06d}.npy', lambda f: np.save(f, connectivity, allow_pickle=False))
        archive.append(tile, frame_index=index)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            from backend.physics.em_analysis import solve
            from backend.physics.em_resources import observe
            payload = json.load(sys.stdin)
            smooth = payload.pop('prepare_smooth', False)
            cap = int(os.environ.get('NADOC_EM_MAP_WORKERS', '4'))
            if not 1 <= cap <= 4:
                raise ValueError('NADOC_EM_MAP_WORKERS must be between 1 and 4')
            workers = min(cap, max(1, observe()['cpu_workers']))
            from backend.rendering.em_connectivity_pool import connectivity_workers
            with connectivity_workers(workers if smooth else 1) as triangulate:
                result = solve(payload, arrays=True, progress=progress, tile_sink=save,
                               tile_workers=workers, tile_transform=prepare if smooth else None)
        from backend.physics.em_tile_archive import order_tiles
        order_tiles(archive)
        archive.manifest['map'] = result
        archive.finish()
        _replace(destination / 'result.json', lambda f: f.write(_json(result)))
    except Exception as exc:
        message = str(exc)
        archive.finish(error=message)
        _replace(destination / 'error.json', lambda f: f.write(_json({'error': message})))
        sys.exit(1)


if __name__ == '__main__':
    main()
