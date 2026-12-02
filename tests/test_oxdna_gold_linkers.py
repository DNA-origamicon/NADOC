"""C6 admission, parameter provenance and real guarded export contracts."""

from types import SimpleNamespace

import numpy as np
import pytest

from backend.core.constants import NM_TO_OXDNA
from backend.physics.oxdna_gold_linkers import C6Thiol, resolve_linkers
from experiments.mobile_gold.qualification_fixture import export, fixture


def test_generic_alkyl_and_wrong_chemical_assignments_are_not_silently_admitted():
    c = SimpleNamespace(id="graft", scheme="alkyl_thiol", spacer_nm=1.4)
    with pytest.raises(ValueError, match="explicitly assigned C6"):
        resolve_linkers([c], None, 10)
    with pytest.raises(ValueError, match="unknown conjugation"):
        resolve_linkers([c], {"typo": C6Thiol()}, 10)
    c.scheme = "peg_thiol"
    with pytest.raises(ValueError, match="alkyl_thiol"):
        resolve_linkers([c], {"graft": C6Thiol()}, 10)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rest_nm": float("nan")},
        {"rest_nm": 3.5},
        {"stiffness": float("inf")},
        {"stiffness": 0},
    ],
)
def test_c6_rejects_invalid_or_out_of_scope_parameters(kwargs):
    with pytest.raises(ValueError):
        C6Thiol(**kwargs)


@pytest.mark.parametrize("end", ["5p", "3p"])
@pytest.mark.parametrize("length", [8, 19])
def test_c6_guarded_export_uses_declared_physics_not_seed_spacer(tmp_path, end, length):
    d = fixture(end=end, scheme="alkyl_thiol", spacer_nm=1.4, sequence="T" * length)
    before = d.model_dump_json()
    profile = C6Thiol(rest_nm=1.0, stiffness=3)
    model, _ = export(d, tmp_path / "source", c6_linkers={"graft": profile})
    assert d.model_dump_json() == before
    g = model["grafts"][0]
    assert g["dna"] == (0 if end == "5p" else length - 1)
    assert model["dna_count"] == length
    assert g["length"] == pytest.approx(NM_TO_OXDNA)
    assert g["k"] == 3
    assert g["attach_end"] == end
    assert g["authored_seed_spacer_nm"] == 1.4
    assert g["linker_profile"] == profile.manifest()
    assert model["parameters_qualified"] is False
    line = (tmp_path / "source/mobile_gold.dat").read_text().splitlines()[2]
    np.testing.assert_allclose([float(x) for x in line.split()[-2:]], [NM_TO_OXDNA, 3])


def test_c3_remains_authored_spacer_and_original_stiffness():
    c = SimpleNamespace(id="graft", scheme="direct_thiol", spacer_nm=0.7)
    assert resolve_linkers([c], None, 10)["graft"] == (0.7, 10.0, None)
