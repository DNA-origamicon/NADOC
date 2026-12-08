"""Reject any accelerated mesh that moves, adds, or omits scientific samples."""
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from backend.rendering import em_fast_connectivity as fast


@pytest.mark.parametrize('defect', ['none', 'moved', 'added', 'omitted', 'out-of-range', 'duplicate-volume'])
def test_accelerator_accepts_only_original_complete_vertices(monkeypatch, defect):
    points = np.eye(4, 3)
    vertices = points.copy()
    cells = [[0,1,2,3]]
    if defect == 'moved':
        vertices[0,0] += .001
    elif defect == 'added':
        vertices = np.r_[vertices, [[.1,.1,.1]]]
    elif defect == 'omitted':
        cells = [[0,1,2,2]]
    elif defect == 'out-of-range':
        cells = [[0,1,2,4]]
    elif defect == 'duplicate-volume':
        cells *= 2
    class Info:
        def set_points(self, data):
            np.testing.assert_array_equal(data, points)
    def options(switches):
        assert switches == 'Q'  # no refinement, smoothing or Steiner insertion
    tet = SimpleNamespace(MeshInfo=Info, Options=options,
                          build=lambda *args, **kwargs: SimpleNamespace(points=vertices, elements=cells))
    monkeypatch.setattr(fast, 'version', lambda _: '2026.1.1')
    monkeypatch.setitem(sys.modules, 'meshpy', SimpleNamespace(tet=tet))
    result = fast.tetrahedra(points)
    if defect == 'none':
        np.testing.assert_array_equal(result, cells)
    else:
        assert result is None


def test_unqualified_mesher_version_retains_qhull_fallback(monkeypatch):
    monkeypatch.setattr(fast, 'version', lambda _: 'unqualified')
    assert fast.tetrahedra(np.eye(4,3)) is None
