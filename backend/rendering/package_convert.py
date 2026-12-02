"""Offline v1 → v2 dedicated package conversion (benchmarks, fixtures, archives).

The browser writes v2 directly; this tool converts an existing v1 package so its
size and renders can be compared. Conversion is verified: every converted request
must resolve to exactly the original v1 request.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
from pathlib import Path
import shutil

from .dedicated_package import RenderPackage
from .package_codec import encode

# Keys under which the browser serialized binary buffers as base64 strings.
_BUFFER_KEYS = {'position', 'normal', 'color', 'uv', 'index', 'data', 'positions', 'values', 'palette'}


def _is_buffer(value) -> bytes | None:
    if not isinstance(value, str) or len(value) < 8 or len(value) % 4:
        return None
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return None


def convert(source: Path, destination: Path, level: int = 6) -> dict:
    package = RenderPackage(source)
    if package.spec['format'] != 'nadoc-dedicated-video-v1':
        raise ValueError('Source is not a v1 package')
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    (destination/'assets').mkdir(parents=True)
    assets, encodings, by_raw = {}, {}, {}
    stats = {'buffers': 0, 'reused': 0, 'raw_bytes': 0, 'stored_bytes': 0}

    def put(raw: bytes, text: bool = False) -> str:
        stats['buffers'] += 1
        stats['raw_bytes'] += len(raw)
        key = hashlib.sha256(raw).hexdigest()
        if key in by_raw:
            stats['reused'] += 1
            return by_raw[key]
        candidates = [encode(raw, 'raw')]
        if len(raw) >= 1024:
            candidates.append(encode(raw, 'gzip', level))
            if not text and len(raw) % 4 == 0:
                candidates.append(encode(raw, 'shuffle4-gzip', level))
        stored, encoding = min(candidates, key=lambda c: len(c[0]))
        if encoding['codec'] != 'raw' and len(stored) >= len(raw) * .98:
            stored, encoding = candidates[0]
        name = 'assets/' + hashlib.sha256(stored).hexdigest()
        (destination/name).write_bytes(stored)
        assets[name], encodings[name] = hashlib.sha256(stored).hexdigest(), encoding
        stats['stored_bytes'] += len(stored)
        by_raw[key] = name
        return name

    def externalize(value, key=None):
        if isinstance(value, dict):
            return {k: externalize(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [externalize(v, key) for v in value]
        raw = _is_buffer(value) if key in _BUFFER_KEYS else None
        return {'$asset': put(raw)} if raw is not None else value

    frames, originals = [], {}
    for frame in package.spec['frames']:
        tiles = []
        for tile in frame['tiles']:
            original = json.loads(package.read(tile['request']))
            converted = externalize(original)
            name = put(json.dumps(converted, separators=(',', ':')).encode(), text=True)
            originals[name] = original
            post = dict(tile['post'])
            post['depth'] = put(package.read(post['depth'])) if post.get('depth') else post.get('depth')
            post['shaders'] = put(package.read(post['shaders']), text=True)
            post['cells'] = [{k: put(package.read(v)) for k, v in cell.items()} for cell in post.get('cells', [])]
            tiles.append({**tile, 'request': name, 'post': post})
        frames.append({**frame, 'tiles': tiles})
    spec = {**package.spec, 'format': 'nadoc-dedicated-video-v2', 'frames': frames,
            'assets': assets, 'encodings': encodings, 'package_stats': stats}
    (destination/'manifest.json').write_text(json.dumps(spec))
    for extra in ('THREE_LICENSE.txt',):
        if (Path(source)/extra).exists():
            shutil.copyfile(Path(source)/extra, destination/extra)
    converted = RenderPackage(destination)
    for frame in converted.spec['frames']:
        for tile in frame['tiles']:
            if converted.request(tile) != originals[tile['request']]:
                raise ValueError('Converted request differs from the v1 original')
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source'); parser.add_argument('destination')
    parser.add_argument('--level', type=int, default=6)
    args = parser.parse_args()
    print(json.dumps(convert(Path(args.source), Path(args.destination), args.level)))


if __name__ == '__main__':
    main()
