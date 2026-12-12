"""Recorded real-design regression for adding a second nanoparticle tether."""
import numpy as np
import pytest

from backend.api.part_proof_commands import dependencies, execute_long
from backend.core.models import Design
from backend.core.nanoparticle_kinematics import _collect_anchors
from backend.core.part_history_contract import assess_part_history
from experiments.nanoparticle_distal_review import append_fit
from tests.plasmonic_input import PLASMONIC_PATH, read_plasmonic_input

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_plasmonic_second_nearest_preserves_first_link_and_replays(monkeypatch):
    from backend.core import nanoparticle_distal_placement as placement
    native_place = placement.place_distal
    reports = []

    def observed_place(*args, **kwargs):
        result = native_place(*args, **kwargs)
        reports.append(result[1])
        return result

    monkeypatch.setattr(placement, 'place_distal', observed_place)
    path = PLASMONIC_PATH
    raw = read_plasmonic_input(path)
    source = Design.model_validate_json(raw)
    owner = next(c for c in source.nanoparticle_conjugations
                 if any(r.bound_overhang_id for r in c.surface_strands))
    particle = next(p for p in source.nanoparticles if p.id == owner.nanoparticle_id)
    center = particle.pose.to_array()[:3, 3]
    complement = owner.sequence.translate(str.maketrans('ACGT', 'TGCA'))[::-1]
    ranked = sorted((o for o in source.overhangs if not o.auxiliary_endpoint and o.sequence == complement),
                    key=lambda o: np.linalg.norm(np.asarray(o.pivot) - center))
    target = ranked[1]
    previous = {r.strand_id: r.bound_overhang_id for r in owner.surface_strands if r.bound_overhang_id}
    assert target.id not in previous.values()
    before_anchors = _collect_anchors(source, particle.id)
    candidate = append_fit(source, 'nanoparticle-attach-overhang',
                           {'nanoparticle_id': particle.id, 'overhang_id': target.id})
    assert reports and reports[0]['placement_method'] == 'capsule-two-link-contact-v1'
    assert reports[0]['contact_twist_evaluations'] == 1
    assert reports[0]['collision_evaluations'] == reports[0]['contact_derivative_evaluations'] == 0
    current = next(c for c in candidate.nanoparticle_conjugations if c.id == owner.id)
    bindings = {r.strand_id: r.bound_overhang_id for r in current.surface_strands if r.bound_overhang_id}
    assert previous.items() <= bindings.items()
    assert target.id in bindings.values() and len(bindings) == len(previous) + 1
    assert len(current.surface_strands) == len(owner.surface_strands)
    pose = next(p for p in candidate.nanoparticles if p.id == particle.id).pose.to_array()
    anchors = _collect_anchors(candidate, particle.id)
    assert len(anchors) == len(before_anchors) + 1
    old = {a.overhang_id: a for a in before_anchors}
    for anchor in anchors:
        assert np.linalg.norm(pose[:3, :3] @ anchor.local_joint + pose[:3, 3] - anchor.root) == pytest.approx(anchor.link_radius, abs=1e-6)
        if anchor.overhang_id in old:
            assert anchor.root == pytest.approx(old[anchor.overhang_id].root, abs=1e-7)
            assert anchor.root_bond.length_nm == pytest.approx(old[anchor.overhang_id].root_bond.length_nm, abs=1e-7)
            assert anchor.export_root_bond.length_nm == pytest.approx(old[anchor.overhang_id].export_root_bond.length_nm, abs=1e-7)
    assert [p for p in candidate.nanoparticles if p.id != particle.id] == [p for p in source.nanoparticles if p.id != particle.id]
    reopened = Design.model_validate_json(candidate.model_dump_json())
    assert len(reopened.feature_log) == len(source.feature_log) + 1
    proof = assess_part_history(reopened, execute=execute_long, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    assert path.read_bytes() == raw
