from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np
import pytest
from backend.rendering.optix_pixels import read_render_pixels


@pytest.mark.parametrize('fallback,bad_length', [(False, False), (True, False), (True, True)])
def test_readback_preserves_float_values_and_cleans_compatibility_image(tmp_path, monkeypatch, fallback, bad_length):
    class Pixels:
        def __init__(self, count):
            self.count = count

        def __len__(self):
            return self.count

        def foreach_get(self, target):
            target[:] = np.arange(self.count, dtype='f4') / 7

    removed = []
    image = SimpleNamespace(pixels=Pixels(0 if fallback else 16),
                            save_render=lambda path, **_: Path(path).write_bytes(b'compatibility'))
    loaded = SimpleNamespace(pixels=Pixels(15 if bad_length else 16))
    images = SimpleNamespace(get=lambda _: image, load=lambda *a, **k: loaded, remove=removed.append)
    monkeypatch.setitem(sys.modules, 'bpy', SimpleNamespace(data=SimpleNamespace(images=images), context=SimpleNamespace(scene=None)))
    if bad_length:
        with pytest.raises(RuntimeError, match='Incomplete'):
            read_render_pixels(tmp_path / 'frame.rgba', 2, 2, lambda *a: None)
    else:
        result, mode = read_render_pixels(tmp_path / 'frame.rgba', 2, 2, lambda *a: None)
        assert mode == ('exr' if fallback else 'direct')
        np.testing.assert_array_equal(result, np.arange(16, dtype='f4') / 7)
    assert removed == ([loaded] if fallback else [])
    assert list(tmp_path.iterdir()) == []
