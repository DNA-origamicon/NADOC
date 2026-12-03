"""Lossless v2 dedicated packages: codecs, verified decode and v1 equivalence."""
import base64
import gzip
import hashlib
import json

import numpy as np
import pytest

from backend.rendering import package_codec as codec
from backend.rendering.dedicated_package import RenderPackage
from backend.rendering.package_convert import convert


def test_shuffle_is_an_exact_permutation():
    raw = np.arange(1000, dtype='<f4').tobytes()
    planes = codec.shuffle4(raw)
    assert planes != raw and sorted(planes) == sorted(raw)
    assert codec.unshuffle4(planes) == raw
    with pytest.raises(ValueError):
        codec.shuffle4(b'abc')


@pytest.mark.parametrize('name', codec.CODECS)
def test_round_trip_and_verified_decode(name):
    raw = (np.linspace(-40, 40, 30000, dtype='<f4')).tobytes()
    stored, encoding = codec.encode(raw, name)
    assert codec.decode(stored, encoding) == raw
    if name == 'shuffle4-gzip':
        assert len(stored) < len(codec.encode(raw, 'gzip')[0]) < len(raw)


def test_decode_rejects_tampering_truncation_and_bombs():
    raw = bytes(range(256)) * 64
    stored, encoding = codec.encode(raw, 'gzip')
    with pytest.raises(ValueError, match='checksum'):
        codec.decode(stored, {**encoding, 'raw_sha256': '0' * 64})
    with pytest.raises(ValueError):
        codec.decode(stored[:-12], encoding)
    bomb = gzip.compress(b'\0' * 10_000_000)
    with pytest.raises(ValueError, match='declared size'):
        codec.decode(bomb, {'codec': 'gzip', 'raw_bytes': 100, 'raw_sha256': '0' * 64})
    with pytest.raises(ValueError):
        codec.validate_encoding({'codec': 'zstd', 'raw_bytes': 1, 'raw_sha256': '0' * 64})


def _v1(path, frames=2):
    path.mkdir(); (path/'assets').mkdir()
    assets = {}
    def asset(raw, name):
        (path/name).write_bytes(raw); assets[name] = hashlib.sha256(raw).hexdigest(); return name
    index = np.arange(3000, dtype='<u4').tobytes()            # constant topology
    shader = asset(json.dumps({'vertex': 'x' * 2000}).encode(), 'assets/' + '1' * 64)
    tiles = []
    for f in range(frames):
        position = (np.random.default_rng(f).normal(size=3000 * 3)).astype('<f4').tobytes()
        request = {'meshes': [{'position': base64.b64encode(position).decode(), 'index': base64.b64encode(index).decode(),
                               'groups': [{'start': 0, 'count': 3000}], 'materials': [{'color': [1, 0, 0], 'palette': None}]}],
                   'volumes': [], 'background': '#ffffff', 'width': 4, 'height': 4}
        depth = asset(np.full(16, f, '<f4').tobytes(), 'assets/' + hashlib.sha256(np.full(16, f, '<f4').tobytes()).hexdigest())
        name = asset(json.dumps(request).encode(), f'request-{f:06d}.json')
        tiles.append({'index': f, 'tiles': [{'request': name, 'post': {'settings': {}, 'shaders': shader, 'cells': [], 'depth': depth,
            'tileView': {'width': 4, 'height': 4, 'coreWidth': 2, 'coreHeight': 2, 'left': 0, 'top': 0, 'cropX': 1, 'cropY': 1}}}]})
    (path/'manifest.json').write_text(json.dumps({'format': 'nadoc-dedicated-video-v1', 'width': 2, 'height': 2,
                                                  'fps': 30, 'frames': tiles, 'assets': assets}))
    return RenderPackage(path)


def test_v2_resolves_to_identical_v1_requests_and_dedupes(tmp_path):
    v1 = _v1(tmp_path/'v1', frames=3)
    stats = convert(tmp_path/'v1', tmp_path/'v2')
    v2 = RenderPackage(tmp_path/'v2')
    for a, b in zip(v1.spec['frames'], v2.spec['frames']):
        assert v2.request(b['tiles'][0]) == v1.request(a['tiles'][0])
        native = v2.native_request(b['tiles'][0])
        legacy = v1.request(a['tiles'][0])
        for key in ('position', 'index'):
            assert isinstance(native['meshes'][0][key], bytes)
            assert native['meshes'][0][key] == base64.b64decode(legacy['meshes'][0][key])
        assert v2.read(b['tiles'][0]['post']['depth']) == v1.read(a['tiles'][0]['post']['depth'])
    assert stats['reused'] >= 4          # shared topology index and shader across frames
    v1_bytes = sum((tmp_path/'v1'/n).stat().st_size for n in v1.spec['assets'])
    v2_bytes = sum((tmp_path/'v2'/n).stat().st_size for n in v2.spec['assets'])
    assert v2_bytes < v1_bytes * .7


def test_v2_requires_encodings_and_rejects_foreign_references(tmp_path):
    _v1(tmp_path/'v1')
    convert(tmp_path/'v1', tmp_path/'v2')
    manifest = json.loads((tmp_path/'v2'/'manifest.json').read_text())
    broken = dict(manifest); broken['encodings'] = {}
    (tmp_path/'v2'/'manifest.json').write_text(json.dumps(broken))
    with pytest.raises(ValueError, match='encoding'):
        RenderPackage(tmp_path/'v2')
    (tmp_path/'v2'/'manifest.json').write_text(json.dumps(manifest))
    package = RenderPackage(tmp_path/'v2')
    with pytest.raises(ValueError):
        package._resolve({'$asset': '../../etc/passwd'})
    with pytest.raises(ValueError, match='reference'):
        package._resolve({'$asset': next(iter(manifest['assets'])), 'extra': 1})
