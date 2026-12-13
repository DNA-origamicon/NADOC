"""Exercise real Corner, loop, AutoScaffold and AutoStaple commands in both orders."""
import json

import pytest
from fastapi import HTTPException

from backend.api import headless_build as editor, state
from backend.api.part_proof_commands import dependencies, execute
from backend.api.routes_corner import (
    ApplyMiter, CreateCornerRequest, PreviewMiter, apply_phase_miter, create_corner, preview_phase_miter,
)
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import assess_part_history
from backend.core.phase_miter_ports import port_bounds
from backend.core.topology_integrity import forced_edge, junction_errors, occupancy_errors, slot
from scripts.agent_structure_guard import audit, publish


def cut(method, size=4, *, marks=True, length=129):
    doc = editor.create_bundle([(r, c) for r in range(size) for c in range(size)], length,
                               lattice=LatticeType.SQUARE, ligate_adjacent=False)
    hid = doc.helices[0].id
    if marks:
        editor.loop_skip(hid, 16, 1)
        editor.loop_skip(hid, length - 19, -1)
    source, revision = state.copy_for_persist()
    args = dict(expected_design_id=source.id, expected_revision=revision,
                cluster_id=source.cluster_transforms[0].id, position_bp=length // 2, angle_deg=90, direction_deg=0)
    if method == "phase":
        preview = json.loads(preview_phase_miter(PreviewMiter(**args)).body)
        topology = preview["candidate"]["display_topology"]
        assert len(topology["strands"]) == 2 * size**2
        assert all(len(s["domains"]) == 2 for s in topology["strands"])
        response = apply_phase_miter(ApplyMiter(**args, assignment=preview["assignment"],
                                                preview_token=preview["preview_token"]))
        assert json.loads(response.body)["design"]["strands"] == topology["strands"]
    else:
        create_corner(CreateCornerRequest(**args))
    return state.get_or_404()


def moving_ids(d):
    return {h.id for h in d.helices if (h.phase_miter.moving if h.phase_miter
            else ":outgoing-frame:" in (h.lattice_frame_id or ""))}


def seams(d):
    return backbone_continuation_edges(d) | {forced_edge(f) for f in d.forced_ligations}


def check_route(d, initial):
    assert not occupancy_errors(d) and not junction_errors(d)
    assert len(d.scaffolds()) == 1
    assert seams(d) == initial
    walked = {(slot(a.helix_id, a.end_bp, a.direction), slot(b.helix_id, b.start_bp, b.direction))
              for s in d.strands for a, b in zip(s.domains, s.domains[1:])}
    assert initial <= walked
    axes = {h.id: h for h in d.helices}
    moving = moving_ids(d)
    clearance = {}
    for pair in initial:
        for hid, bp, direction in pair:
            h = axes[hid]
            if h.direction.value == direction:
                clearance[hid] = port_bounds(h) if h.phase_miter else (bp, bp)
    kinds = set()
    for xo in d.crossovers:
        assert (xo.half_a.helix_id in moving) == (xo.half_b.helix_id in moving)
        for half in (xo.half_a, xo.half_b):
            h = axes[half.helix_id]
            assert half.index not in {m.bp_index for m in h.loop_skips}
            scaffold = half.strand == h.direction
            kinds.add(scaffold)
            if scaffold:
                lo, hi = clearance[h.id]
                margin = 16 if d.lattice_type == LatticeType.SQUARE else 14
                assert half.index < lo - margin or half.index > hi + margin
    assert kinds == {True, False}


@pytest.mark.slow
@pytest.mark.parametrize("method,seamless", [("phase", False), ("phase", True), ("routed", True)])
def test_route_corner_arms(tmp_path, method, seamless):
    with editor.scratch_session(LatticeType.SQUARE):
        d = cut(method)
        initial = seams(d)
        assert len(initial) == 32
        moving = moving_ids(d)
        marks = [(h.id in moving, m.bp_index, m.delta) for h in d.helices for m in h.loop_skips]
        assert sorted(marks) == [(False, 16, 1), (True, 110, -1)]
        h = next(h for h in d.helices if h.id in moving and h.loop_skips)
        editor.loop_skip(h.id, 106, 1)
        if method == "phase":
            with pytest.raises(HTTPException, match="fitted miter port"):
                editor.loop_skip(h.id, port_bounds(h)[0], -1)
        editor.auto_scaffold(seamless=seamless)
        d = editor.full_autostaple()
        check_route(d, initial)
        assert [(m.bp_index, m.delta) for m in d.find_helix(h.id).loop_skips] == [(106, 1), (110, -1)]
        if method == "routed":
            proof = assess_part_history(d, execute=execute, dependencies=dependencies)
            assert proof["status"] == "verified", proof
        elif seamless:
            editor.auto_scaffold(seamless=True)
            check_route(editor.full_autostaple(), initial)
        else:
            path = tmp_path / "__e2e__routed_miter.nadoc"
            publish(d, path)
            reopened = Design.model_validate_json(path.read_bytes())
            assert audit(reopened)["status"] == "verified"
            check_route(reopened, initial)


def test_periodic_marks_stay_on_their_own_arm_and_avoid_ports():
    with editor.scratch_session(LatticeType.SQUARE):
        before = cut("phase", 2, marks=False)
        after = editor.apply_loop_skip_deformations()
        assert seams(before) == seams(after)
        for h in after.helices:
            lo, hi = port_bounds(h)
            assert h.loop_skips
            assert all(h.bp_start <= m.bp_index < h.bp_start + h.length_bp
                       and not lo <= m.bp_index <= hi for m in h.loop_skips)


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
def test_moving_copies_follow_rigid_pose_and_sequence_order(lattice):
    import numpy as np
    from backend.core.design_geometry import _geometry_for_design
    from backend.core.phase_miter import RISE
    from backend.core.sequences import strand_sequence_length
    from backend.api.routes_assign_sequences import _ScaffoldSeqBody, assign_scaffold_sequence_endpoint

    with editor.scratch_session(lattice):
        d = editor.create_bundle([(0, 0), (0, 1)], 129, lattice=lattice, ligate_adjacent=False)
        for h in d.helices:
            editor.loop_skip(h.id, 100, 2)
            editor.loop_skip(h.id, 110, -1)
        cluster = d.cluster_transforms[0].id
        assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(
            scaffold_name="custom", custom_sequence="C" * 130, cluster_id=cluster))
        editor.assign_staple_sequences()
        source, revision = state.copy_for_persist()

        def copies(doc, hid):
            records = [r for r in _geometry_for_design(doc) if r["helix_id"] == hid]
            assert not any(r["bp_index"] == 110 for r in records)
            result = np.array([r["backbone_position"] for r in records if r["bp_index"] == 100])
            assert result.shape == (6, 3)
            return result

        apply_phase_miter(ApplyMiter(expected_design_id=source.id, expected_revision=revision,
            cluster_id=cluster, position_bp=64, angle_deg=90, direction_deg=0, assignment="CG"))
        after = state.get_or_404()
        for s in after.strands:
            assert s.sequence == ("C" if s.is_scaffold else "G") * strand_sequence_length(after, s)
        for h in after.helices:
            if not h.phase_miter.moving:
                assert not h.loop_skips
                continue
            old = next(a for a in source.helices if a.grid_pos == h.grid_pos)
            xyz = copies(source, old.id)
            pivot = np.array([0, 0, 64 * RISE])
            expected = (xyz - pivot)[:, [0, 2, 1]] * [1, 1, -1] + pivot
            np.testing.assert_allclose(copies(after, h.id), expected, atol=1e-6)


@pytest.mark.slow
@pytest.mark.parametrize("method", ["routed", "phase"])
def test_honeycomb_corner_clearance(method):
    from tests.conftest import SIX_HB_CELLS

    with editor.scratch_session(LatticeType.HONEYCOMB):
        editor.create_bundle(SIX_HB_CELLS, 168, lattice=LatticeType.HONEYCOMB, ligate_adjacent=False)
        d, revision = state.copy_for_persist()
        args = dict(cluster_id=d.cluster_transforms[0].id, position_bp=84,
                    angle_deg=60, direction_deg=0, expected_design_id=d.id, expected_revision=revision)
        if method == "phase":
            apply_phase_miter(ApplyMiter(**args, assignment="TT"))
        else:
            create_corner(CreateCornerRequest(**args))
        initial = seams(state.get_or_404())
        assert len(initial) == 12
        editor.auto_scaffold(seamless=False)
        check_route(editor.full_autostaple(), initial)


@pytest.mark.slow
@pytest.mark.parametrize("seamless", [False, True])
def test_large_square_uses_direct_route(monkeypatch, seamless):
    def reject_search(*args, **kwargs):
        pytest.fail("The rectangular miter has a connected route without integer search")

    with editor.scratch_session(LatticeType.SQUARE):
        d = cut("phase", 8, length=257)
        initial = seams(d)
        assert len(initial) == 128
        monkeypatch.setattr("backend.core.routing_solve_cache.solve", reject_search)
        routed = editor.auto_scaffold(seamless=seamless)
        assert len(routed.crossovers) == (64 if seamless else 126)
        check_route(editor.full_autostaple(), initial)


def test_post_cut_edits_preserve_sequence_at_retained_sites():
    from backend.api.routes_assign_sequences import _ScaffoldSeqBody, assign_scaffold_sequence_endpoint
    from backend.core.atomistic import _build_sequence_map
    from backend.core.sequences import strand_sequence_length

    with editor.scratch_session(LatticeType.SQUARE):
        d = editor.create_bundle([(0, 0), (0, 1), (1, 0), (1, 1)], 129,
                                 lattice=LatticeType.SQUARE, ligate_adjacent=False)
        cluster = d.cluster_transforms[0].id
        assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(
            scaffold_name="custom", custom_sequence="C" * 129, cluster_id=cluster))
        editor.assign_staple_sequences()
        source, revision = state.copy_for_persist()
        apply_phase_miter(ApplyMiter(expected_design_id=source.id, expected_revision=revision,
            cluster_id=cluster, position_bp=64, angle_deg=90, direction_deg=0, assignment="CG"))
        before = state.get_or_404()
        h = next(h for h in before.helices if h.phase_miter.moving)
        original = _build_sequence_map(before)
        edited = editor.loop_skip(h.id, 110, 1)
        current = _build_sequence_map(edited)
        assert all(current[k] == base for k, base in original.items())
        assert current[h.id, 110, "REVERSE", 1] == current[h.id, 110, "FORWARD", 1] == "N"
        assert _build_sequence_map(editor.loop_skip(h.id, 110, 0)) == original
        editor.loop_skip(h.id, 110, 1)
        routed = editor.auto_scaffold(seamless=True)
        assert len(routed.scaffolds()) == 1
        assert all(len(s.sequence) == strand_sequence_length(routed, s) for s in routed.strands)
        periodic = editor.apply_loop_skip_deformations()
        assert all(len(s.sequence) == strand_sequence_length(periodic, s) for s in periodic.strands)
        assert audit(state.copy_for_persist()[0])["status"] == "verified"
