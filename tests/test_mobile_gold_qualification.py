"""Independent reference and acceptance tests; no native sampling at collection."""

import numpy as np
import pytest
from scipy.integrate import quad

from experiments.mobile_gold.qualification_equilibrium import interval
from experiments.mobile_gold.qualification_reference import boltzmann
from experiments.mobile_gold.qualification_run import trajectory


def parameters(exclusion=100.0):
    return {
        "dna_count": 1,
        "cores": [{"index": 1, "radius": 5.0}],
        "grafts": [
            {"dna": 0, "core": 0, "site": [5.0, 0.0, 0.0], "length": 0.8, "k": 10.0}
        ],
        "clearance_nm": 0.4,
        "exclusion_k": exclusion,
    }


def test_radial_reference_includes_jacobian_and_free_rotations():
    result = boltzmann(parameters(0.0), order=80)
    density = lambda r: r * r * np.exp(-0.5 * 10 * (r - 0.8) ** 2 / 0.1)
    norm = quad(density, 0, 3, epsabs=1e-12)[0]
    expected = quad(lambda r: r * density(r), 0, 3, epsabs=1e-12)[0] / norm
    assert result["r"]["mean"] == pytest.approx(expected, abs=1e-10)
    assert result["r"]["mean"] > 0.82  # A Gaussian centered on l0 is the wrong oracle.
    for key in ("c", "v"):
        assert result[key]["mean"] == pytest.approx(0, abs=1e-12)
        assert result[key]["second"] == pytest.approx(1 / 3, abs=1e-12)


def test_sterics_bias_graft_and_backbone_orientations_and_quadrature_converges():
    coarse, fine = [boltzmann(parameters(), order=n) for n in (80, 160)]
    assert fine["c"]["mean"] > 0.5
    assert fine["v"]["mean"] < -0.2
    assert fine["penetration"]["mean"] < 1e-40
    for key in fine:
        for stat in ("mean", "second"):
            assert coarse[key][stat] == pytest.approx(fine[key][stat], abs=5e-6)
    for key in ("r", "c", "v"):
        assert np.all(np.diff(fine[key]["cdf"]) >= 0)
        assert fine[key]["cdf"][0] == pytest.approx(0)
        assert fine[key]["cdf"][-1] == pytest.approx(1)


def test_uncertainty_cannot_be_used_to_pass_uninformative_sampling():
    assert not interval([0.1, 1.9, 0.1, 1.9], 1.0, 0.1)["passed"]
    assert interval([0.99, 1.01, 0.99, 1.01], 1.0, 0.1)["passed"]
    assert not interval([1.2] * 8, 1.0, 0.1)["passed"]


def test_coating_cannot_inherit_bare_gold_equilibrium_reference():
    model = {**parameters(), "coating": [{"radius": 2.0}]}
    with pytest.raises(ValueError, match="Boltzmann oracle"):
        boltzmann(model)


def test_trajectory_rejects_truncated_frame(tmp_path):
    # Parser-only text fixture, no molecular coordinates/structure authored.
    path = tmp_path / "truncated.txt"
    path.write_text("t = 0\nb = 1 1 1\n")
    with pytest.raises(ValueError, match="Incomplete"):
        trajectory(path, 2)
