"""Native root measurements can be reused only by their exact emitted object."""
import pytest

from backend.core.models import Design
from backend.core.design_geometry import fitting_geometry
from backend.core import nanoparticle_kinematics as kinematics
from tests.plasmonic_input import read_plasmonic_input

pytestmark = pytest.mark.headless


def test_exact_emission_reuses_root_measurements_but_another_object_rechecks(monkeypatch):
    design = Design.model_validate_json(read_plasmonic_input())
    particle = 'b888ceb6-a433-40fd-b176-0338f6968d2c'
    geometry = fitting_geometry(design)
    original = kinematics._collect_anchors(design, particle, geometry=geometry)
    assert len(original) == 1
    readings = {a.overhang_id: (design, a.root_bond, a.export_root_bond) for a in original}
    calls = []
    read = kinematics.overhang_root_bond

    def counted(*args, **kwargs):
        calls.append((args[0], kwargs.get('fast_bridges', True)))
        return read(*args, **kwargs)

    monkeypatch.setattr(kinematics, 'overhang_root_bond', counted)
    reused = kinematics._collect_anchors(design, particle, geometry=geometry, checked_roots=readings)
    assert not calls
    assert reused[0].root_bond is original[0].root_bond
    assert reused[0].export_root_bond is original[0].export_root_bond
    other = design.model_copy()
    rebuilt = kinematics._collect_anchors(other, particle, geometry=geometry, checked_roots=readings)
    assert len(calls) == 2 and all(owner is other for owner, _ in calls)
    assert rebuilt[0].root_bond.length_nm == pytest.approx(original[0].root_bond.length_nm, abs=1e-14)
    assert rebuilt[0].export_root_bond.length_nm == pytest.approx(original[0].export_root_bond.length_nm, abs=1e-14)
