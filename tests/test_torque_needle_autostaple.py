"""Integration regression for the complete joined ring with five-domain rails."""
from pathlib import Path

import pytest

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.part_auto_commands import build
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.models import Design, LatticeType
from backend.core.revolute_scaffold import periodic_edges
from backend.core.staple_length_limit import staple_lengths
from backend.core.topology_integrity import forced_edge, junction_errors, occupancy_errors


NEEDLE = Path(__file__).parents[1] / "workspace/Shared Designs/Torque Needle/Torque needle - routed tangent rails.nadoc"


def _coverage(part):
    return {(d.helix_id, bp, d.direction) for s in part.staples() for d in s.domains
            for bp in range(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp) + 1)}


@pytest.mark.slow
@pytest.mark.skipif(not NEEDLE.is_file(), reason="Shared torque needle is unavailable")
def test_joined_ring_releases_rail_interiors_and_bridges_occupied_caps():
    before = Design.model_validate_json(NEEDLE.read_bytes())
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            state.load_design(before)
            name = "assigned" if before.scaffolds()[0].sequence else "M13mp18"
            routed = editor.full_autostaple(scaffold_name=name, revolute_seam=True)
            entry = routed.feature_log[-1]
            assert entry.params["join_staple_routing"] == 2 and entry.params["revolute_seam"]
            assert routed.helices == before.helices and routed.deformations == before.deformations
            assert routed.scaffolds()[0].domains == before.scaffolds()[0].domains
            assert backbone_continuation_edges(routed) == backbone_continuation_edges(before)
            assert _coverage(before) == _coverage(routed)
            assert not junction_errors(routed) and not occupancy_errors(routed)
            lengths, _ = staple_lengths(routed)
            assert max(lengths.values()) <= 60
            assert all(len(s.sequence) == lengths[s.id] for s in routed.staples())
            seams = {forced_edge(f) for f in routed.forced_ligations if f.is_periodic_seam}
            assert len(seams) == 24
            for (hid, donor, direction), (_, acceptor, _) in periodic_edges(before):
                opposite = "REVERSE" if direction == "FORWARD" else "FORWARD"
                assert ((hid, acceptor, opposite), (hid, donor, opposite)) in seams
            replay = build(entry.op_kind, before, entry.params)
            assert replay.strands == routed.strands
            assert replay.crossovers == routed.crossovers
            assert replay.forced_ligations == routed.forced_ligations
            again = editor.full_autostaple(scaffold_name="assigned", revolute_seam=True)
            assert again.forced_ligations == routed.forced_ligations
            def sites(part):
                return {(x.half_a.helix_id, x.half_b.helix_id, x.half_a.index) for x in part.crossovers}
            assert sites(again) == sites(routed)
            assert max(staple_lengths(again)[0].values()) <= 60
    finally:
        _skip_geometry.reset(token)


SWEPT = NEEDLE.with_name("Torque needle - swept spokes.nadoc")


@pytest.mark.slow
@pytest.mark.skipif(not SWEPT.is_file(), reason="Shared swept needle is unavailable")
def test_face_seam_releases_mixed_rail_chains_without_losing_tip_or_wheel():
    before = Design.model_validate_json(SWEPT.read_bytes())
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            state.load_design(before)
            routed = editor.full_autostaple(revolute_seam=True, max_staple_length=56)
            entry = routed.feature_log[-1]
            from backend.api.crud import unligated_crossover_ids
            from backend.core.validator import validate_design
            assert entry.params["junction_routing"] == 1
            assert validate_design(routed).passed and not unligated_crossover_ids(routed)
            assert backbone_continuation_edges(routed) == backbone_continuation_edges(before)

            def bows(part):
                return {(frozenset((xo.half_a.helix_id, xo.half_b.helix_id)), xo.half_a.index)
                        for xo in part.crossovers if xo.process_id == "auto_crossover"}

            wheel = frozenset((before.helices[1].id, before.helices[3].id))
            assert {(wheel, 231), (wheel, 232)} <= bows(routed)
            legacy = build(entry.op_kind, before, {k: v for k, v in entry.params.items() if k != "junction_routing"})
            assert (wheel, 232) not in bows(legacy)
            assert bows(legacy) < bows(routed)
            assert entry.params["join_staple_routing"] == 3
            assert _coverage(before) == _coverage(routed)
            assert routed.scaffolds()[0].domains == before.scaffolds()[0].domains
            assert not junction_errors(routed) and not occupancy_errors(routed)
            assert max(staple_lengths(routed)[0].values()) <= 56
            assert sum(f.is_periodic_seam for f in routed.forced_ligations) == 6
            assert [f for f in routed.forced_ligations if not f.is_periodic_seam] == before.forced_ligations
            replay = build(entry.op_kind, before, entry.params)
            assert replay.strands == routed.strands
            assert replay.crossovers == routed.crossovers
            assert replay.forced_ligations == routed.forced_ligations
            again = editor.full_autostaple(scaffold_name="assigned", revolute_seam=True, max_staple_length=56)
            assert bows(again) == bows(routed)
            assert again.forced_ligations == routed.forced_ligations
    finally:
        _skip_geometry.reset(token)


@pytest.mark.slow
@pytest.mark.skipif(not SWEPT.is_file(), reason="Shared swept needle is unavailable")
def test_revolute_caps_allow_internal_duplex_loops_and_skips():
    from backend.core.validator import validate_design

    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            state.load_design(Design.model_validate_json(SWEPT.read_bytes()))
            # The wheel's bend correction marks both polarities near the seam.
            editor.loop_skip("h_XY_0_0", 6, 1)
            before = editor.loop_skip("h_XY_0_1", 6, -1)
            routed = editor.full_autostaple(revolute_seam=True, max_staple_length=56)
            assert validate_design(routed).passed
            assert routed.helices == before.helices
            assert _coverage(routed) == _coverage(before)
            assert sum(f.is_periodic_seam for f in routed.forced_ligations) == 6
            assert max(staple_lengths(routed)[0].values()) <= 56
            entry = routed.feature_log[-1]
            replay = build(entry.op_kind, before, entry.params)
            assert replay.strands == routed.strands
            assert replay.forced_ligations == routed.forced_ligations
    finally:
        _skip_geometry.reset(token)
