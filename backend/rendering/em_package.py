"""Portable derived EM dependency for a dedicated renderer; no document authoring.

This package is independent of the browser and contains no executable commands,
credentials or references to the user's workspace. Rendering geometry/cameras and
final Appearance compositing are separate dependencies, not inferred here.
"""
from collections import OrderedDict
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import tempfile

import numpy as np

from backend.physics.em_volume_archive import VolumeArchive, read_frame
from backend.rendering.em_native_volume import prepare_volume

FORMAT = 'nadoc-render-em-v1'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def timeline(schedule, available):
    seen = set()
    for row in schedule:
        index = row['frame_index']
        if type(index) is not int or index < 0 or index in seen:
            raise ValueError('Output frame indices must be unique nonnegative integers')
        seen.add(index)
        fields = row['fields']
        if len(fields) > 2:
            raise ValueError('An EM frame supports at most two crossfade endpoints')
        sources = set()
        for field in fields:
            source, weight = field['source_frame_index'], field['weight']
            if type(source) is not int or source not in available or source in sources:
                raise ValueError('Missing or duplicate EM source frame')
            sources.add(source)
            if type(weight) not in (int, float) or not math.isfinite(weight) or not 0 <= weight <= 1:
                raise ValueError('Invalid EM crossfade weight')
        if fields and not math.isclose(sum(f['weight'] for f in fields), 1, abs_tol=1e-12, rel_tol=0):
            raise ValueError('EM crossfade weights must sum to one')
    if not seen:
        raise ValueError('An EM package needs an explicit output timeline')


def transfer(minimum, color_low, color_high, palette):
    if not all(math.isfinite(v) for v in (minimum, color_low, color_high)) or minimum < 0 or not 0 < color_low < color_high:
        raise ValueError('Invalid EM transfer range')
    if palette.shape != (256, 4) or not np.isfinite(palette).all() or np.any(palette < 0):
        raise ValueError('Expected a finite nonnegative 256 by 4 linear RGBA palette')


def pack(archive, destination, schedule, palette, *, minimum=3, color_low=.1, color_high=100):
    """Copy selected unrounded fields into a self-contained, new directory.

    Explicit endpoint weights describe visual interpolation, never a new Maxwell
    solve or correspondence between unrelated sample grids. An empty field list
    explicitly disables EM for that output frame.
    """
    archive, destination = Path(archive), Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    source_bytes = (archive/'manifest.json').read_bytes()
    source = json.loads(source_bytes)
    available = {row['frame_index']: i for i, row in enumerate(source['frames'])}
    timeline(schedule, available)
    palette = np.asarray(palette, dtype='<f4')
    transfer(minimum, color_low, color_high, palette)
    selected = sorted({field['source_frame_index'] for row in schedule for field in row['fields']})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.em-package-', dir=destination.parent) as scratch:
        stage = Path(scratch)/'package'
        output = VolumeArchive(stage/'fields')
        for index in selected:
            value = read_frame(archive, available[index])
            output.append(value, frame_index=index, time_ps=value.get('time_ps'))
        output.finish()
        np.save(stage/'palette.npy', palette, allow_pickle=False)
        files = {str(p.relative_to(stage)): digest(p) for p in sorted(stage.rglob('*')) if p.is_file()}
        manifest = {'format': FORMAT, 'interpolation': 'visual-crossfade', 'coordinate_units': 'nm',
                    'schedule': schedule, 'transfer': {'minimum': minimum, 'colorLow': color_low, 'colorHigh': color_high},
                    'source_manifest_sha256': hashlib.sha256(source_bytes).hexdigest(), 'files': files}
        (stage/'manifest.json').write_text(json.dumps(manifest, allow_nan=False, indent=2)+'\n')
        stage.rename(destination)
    return manifest


class EMRenderPackage:
    """Browser-free consumer; retain at most two prepared endpoints and 64 MiB.

    Use one instance per serial render worker. Fields larger than the cache budget
    are prepared correctly but not retained. Native JSON wire data is materialized
    only for the requested frame; no complete movie is loaded into memory.
    """
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.manifest = json.loads((self.path/'manifest.json').read_text())
        if self.manifest.get('format') != FORMAT or self.manifest.get('coordinate_units') != 'nm' or self.manifest.get('interpolation') != 'visual-crossfade':
            raise ValueError('Unsupported EM render package')
        for name in self.manifest['files']:
            if name not in ('palette.npy', 'fields/manifest.json') and not re.fullmatch(r'fields/frame-\d{6}\.npz', name):
                raise ValueError('Invalid EM package asset path')
            self.asset(name)
        archive = json.loads(self.asset('fields/manifest.json').read_text())
        self.indices = {row['frame_index']: i for i, row in enumerate(archive['frames'])}
        timeline(self.manifest['schedule'], self.indices)
        self.schedule = {row['frame_index']: row['fields'] for row in self.manifest['schedule']}
        self.palette = np.load(self.asset('palette.npy'), allow_pickle=False)
        self.options = self.manifest['transfer']
        transfer(self.options['minimum'], self.options['colorLow'], self.options['colorHigh'], self.palette)
        self.cache = OrderedDict()
        self.cache_bytes = 0

    def asset(self, name):
        path = self.path/name
        if path.resolve() != path or name not in self.manifest['files'] or digest(path) != self.manifest['files'][name]:
            raise ValueError('EM package asset path/checksum mismatch')
        return path

    def prepare(self, index):
        if index in self.cache:
            self.cache.move_to_end(index)
            return self.cache[index]
        self.asset('fields/manifest.json')
        ordinal = self.indices[index]
        self.asset(f'fields/frame-{ordinal:06d}.npz')
        value = read_frame(self.path/'fields', ordinal)
        arrays = prepare_volume(value, self.options['minimum'])
        for array in arrays.values():
            array.setflags(write=False)
        size = sum(a.nbytes for a in arrays.values())
        if size <= 64*1024**2:
            while self.cache and (len(self.cache) >= 2 or self.cache_bytes+size > 64*1024**2):
                _, old = self.cache.popitem(last=False)
                self.cache_bytes -= sum(a.nbytes for a in old.values())
            self.cache[index] = arrays
            self.cache_bytes += size
        return arrays

    def native_frame(self, frame_index):
        if frame_index not in self.schedule:
            raise ValueError('Output frame absent from the EM package timeline')
        def wire(a):
            return base64.b64encode(np.asarray(a, dtype='<f4').tobytes()).decode('ascii')
        volumes = []
        for field in self.schedule[frame_index]:
            if field['weight'] == 0:
                continue
            arrays = self.prepare(field['source_frame_index'])
            if len(arrays['values']):
                volumes.append({**self.options, 'weight': field['weight'], 'palette': wire(self.palette),
                                'positions': [wire(arrays[f'p{i}']) for i in range(4)], 'values': wire(arrays['values'])})
        return {'volumes': volumes, 'smoothEM': bool(volumes)}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('pack')
    build.add_argument('archive', type=Path)
    build.add_argument('destination', type=Path)
    build.add_argument('--schedule', type=Path, required=True, help='JSON array of output frames and endpoint weights')
    build.add_argument('--palette', type=Path, required=True, help='256 by 4 float32 linear RGBA NPY')
    build.add_argument('--minimum', type=float, default=3)
    build.add_argument('--color-low', type=float, default=.1)
    build.add_argument('--color-high', type=float, default=100)
    prepare = commands.add_parser('prepare')
    prepare.add_argument('package', type=Path)
    prepare.add_argument('--frame', type=int, required=True)
    prepare.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'pack':
        pack(args.archive, args.destination, json.loads(args.schedule.read_text()),
             np.load(args.palette, allow_pickle=False), minimum=args.minimum,
             color_low=args.color_low, color_high=args.color_high)
    else:
        data = EMRenderPackage(args.package).native_frame(args.frame)
        with args.output.open('x') as stream:
            json.dump(data, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
