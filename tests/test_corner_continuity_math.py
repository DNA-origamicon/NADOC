from types import SimpleNamespace
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from experiments.corner_continuity_math import (
    blend_parameters,
    overwrite_selected,
    retain_knots,
)


def test_rotation_interpolation_preserves_ring_and_takes_short_arc():
    p = SimpleNamespace(x0=np.zeros(9), variable_start=6)
    a, b = p.x0.copy(), p.x0.copy()
    a[5], b[5] = np.deg2rad(170), np.deg2rad(-170)
    a[6:], b[6:] = [0, 1, 2], [2, 3, 4]
    x = blend_parameters(p, a, b, 0.5)
    r = Rotation.from_rotvec(x[3:6])
    np.testing.assert_allclose(r.apply([1, 0, 0]), [-1, 0, 0], atol=1e-12)
    ring = np.array([[0.0, 0, 0], [1.0, 0, 0], [0.5, 0.8, 0]])
    np.testing.assert_allclose(
        np.linalg.norm(r.apply(ring)[1] - r.apply(ring)[2]),
        np.linalg.norm(ring[1] - ring[2]),
    )
    np.testing.assert_allclose(x[6:], [1, 2, 3])
    with pytest.raises(ValueError):
        blend_parameters(p, a, b, 1.01)


def test_withheld_solution_cannot_leak_into_seed():
    ref = np.arange(15.0, dtype=float).reshape(5, 3)
    withheld = ref.copy()
    withheld[[1, 3]] = np.nan
    donor = np.array([[6.0, 4, 2], [7.0, 5, 3]])
    actual = overwrite_selected(withheld, [1, 3], donor)
    alternative = ref.copy()
    alternative[[1, 3]] = -999
    np.testing.assert_array_equal(
        actual, overwrite_selected(alternative, [1, 3], donor)
    )
    np.testing.assert_array_equal(actual[[0, 2, 4]], ref[[0, 2, 4]])
    np.testing.assert_array_equal(actual[[1, 3]], donor)
    assert np.isnan(withheld[1]).all()
    with pytest.raises(ValueError):
        overwrite_selected(ref, [1, 1], donor)


def test_removed_knots_cannot_form_recipe_cycles():
    assert retain_knots(["middle"], ["left", "right"])
    assert not retain_knots(["left", "middle"], ["left", "right"])
