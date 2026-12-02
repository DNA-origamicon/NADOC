"""A/B comparison: exact tetrahedral vs experimental voxel-grid EM reflections.

Derives variants of one captured dedicated package that differ ONLY in the native
reflection-volume representation, renders each with the dedicated renderer, and
reports timings and per-pixel differences. Display-only; no document or solved
field is changed.

    uv run --extra dedicated-renderer python experiments/em_voxel_ab.py PACKAGE OUT \
        [--v1 V1_PACKAGE] [--dims 128 256 384]
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

import numpy as np
from PIL import Image, ImageDraw

from backend.rendering.dedicated_package import RenderPackage
from backend.rendering.dedicated_renderer import render
from backend.rendering.package_codec import decode, encode


def variant(source: Path, target: Path, mutate) -> Path:
    """Copy a v2 package, rewriting only request assets through ``mutate``."""
    package = RenderPackage(source)
    if package.spec['format'] != 'nadoc-dedicated-video-v2':
        raise ValueError('A/B variants are derived from v2 packages')
    (target/'assets').mkdir(parents=True)
    spec = json.loads((source/'manifest.json').read_text())
    for name in spec['assets']:
        os.link(source/name, target/name)
    for frame in spec['frames']:
        for tile in frame['tiles']:
            name = tile['request']
            request = json.loads(decode((source/name).read_bytes(), spec['encodings'][name]))
            mutate(request)
            stored, encoding = encode(json.dumps(request, separators=(',', ':')).encode(), 'gzip')
            new = 'assets/' + hashlib.sha256(stored).hexdigest()
            if not (target/new).exists():
                (target/new).write_bytes(stored)
            spec['assets'][new], spec['encodings'][new] = hashlib.sha256(stored).hexdigest(), encoding
            tile['request'] = new
    (target/'manifest.json').write_text(json.dumps(spec))
    RenderPackage(target)
    return target


def set_volumes(representation, dim=None):
    # Volumes stay paired with the compositor's camera-EM cells; only the native
    # reflection representation changes.
    def mutate(request):
        for volume in request.get('volumes', []):
            volume['representation'] = representation
            if dim:
                volume['voxel_dim'] = dim
    return mutate


def frames(folder: Path):
    return [np.asarray(Image.open(p).convert('RGBA'), np.float64) for p in sorted(folder.glob('frame-*.png'))]


def metrics(a, b):
    d = np.abs(a[..., :3] - b[..., :3])
    lum = d.mean(-1)
    return {'rmse_255': float(np.sqrt((d ** 2).mean())), 'max_255': float(d.max()),
            'p99_255': float(np.percentile(lum, 99)), 'pixels_over_2': float((lum > 2).mean()),
            'pixels_over_8': float((lum > 8).mean()), 'identical': bool((a == b).all())}


def native_rows(report):
    rows = []
    for frame in report['frames']:
        native = frame['tiles'][0]['native']
        rows.append({'frame_ms': frame['frame_ms'], 'render_ms': native.get('render_ms'), 'prepare_ms': native.get('prepare_ms'),
                     'cells': native.get('em_volume_cells'), 'voxel': (native.get('em_volume_updates') or {}).get('voxel')})
    return rows


def sheet(path, base, others, labels, scale=8):
    """Exact | variant | |difference| x scale (per row), first frame."""
    h, w = base.shape[:2]
    rows = []
    for other in others:
        diff = np.clip(np.abs(other[..., :3] - base[..., :3]).mean(-1) * scale, 0, 255)
        heat = np.stack([diff, diff * .35, np.zeros_like(diff)], -1)
        rows.append(np.concatenate([base[..., :3], other[..., :3], heat], 1))
    image = Image.fromarray(np.concatenate(rows, 0).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for i, label in enumerate(labels):
        for j, text in enumerate(('Exact tetrahedra', label, f'|difference| x{scale}')):
            draw.text((j * w + 12, i * h + 10), text, fill=(255, 255, 255))
    image.save(path)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--v1', type=Path)
    parser.add_argument('--dims', type=int, nargs='+', default=[128, 256, 384])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    work = args.out/'packages'
    # Experimental variants first: a native failure surfaces before long exact renders.
    packages = {f'voxel-{dim}': variant(args.package, work/f'voxel-{dim}', set_volumes('voxel', dim)) for dim in args.dims}
    packages['tetra-v2'] = args.package
    if args.v1:
        packages['tetra-v1'] = args.v1
    results = {}
    for name, package in packages.items():
        started = time.perf_counter()
        report = await render(package, args.out/'renders'/name, format='mp4')
        results[name] = {'wall_s': time.perf_counter() - started, 'status': report['status'],
                         'median_frame_ms': report.get('median_frame_ms'), 'native': native_rows(report)}
        print(json.dumps({'variant': name, 'wall_s': round(results[name]['wall_s'], 1),
                          'median_frame_s': round((report.get('median_frame_ms') or 0) / 1000, 2)}), flush=True)
    base = frames(args.out/'renders'/'tetra-v2')
    for name in packages:
        if name == 'tetra-v2':
            continue
        other = frames(args.out/'renders'/name)
        results[name]['vs_exact'] = [metrics(a, b) for a, b in zip(base, other)]
    voxel = [n for n in packages if n.startswith('voxel-')]
    sheet(args.out/'comparison-frame0.png', base[0], [frames(args.out/'renders'/n)[0] for n in voxel],
          [n.replace('voxel-', 'Voxel grid ') for n in voxel])
    (args.out/'results.json').write_text(json.dumps(results, indent=1))
    shutil.rmtree(work)   # derived packages are disposable; renders + results retained
    print(json.dumps({k: {'median_frame_s': (v['median_frame_ms'] or 0) / 1000,
                          'rmse_vs_exact': [m['rmse_255'] for m in v.get('vs_exact', [])]} for k, v in results.items()}, indent=1))


if __name__ == '__main__':
    asyncio.run(main())
