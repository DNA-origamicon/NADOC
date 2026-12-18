"""Seamed routing of a complete Revolute with an independently authored rail."""
import pytest

from backend.api import headless_build as editor, part_phase_join, state
from backend.api.doc_context import _skip_geometry
from backend.api.part_proof_commands import dependencies, execute
from backend.api.routes_scaffold_routing import (
    RoutingConfirmation, auto_scaffold_seamed_endpoint, preview_auto_scaffold,
)
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import assess_part_history
from backend.core.revolute_scaffold import bind_scaffold_caps, periodic_edges
from backend.core.scaffold_connections import scaffold_connections
from backend.core.scaffold_invariants import scaffold_routing_invariants
from backend.core.topology_integrity import domain_order_errors, junction_errors, occupancy_errors
from tests.test_phase_join_curve import source


@pytest.fixture
def rail():
    with editor.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            yield source(4, 35)
        finally:
            _skip_geometry.reset(token)


def test_unattached_rail_does_not_change_ring_cap_matching(rail):
    before, _ = rail
    assert not scaffold_connections(before)
    after = editor.auto_scaffold()
    assert len(after.scaffolds()) == 2
    assert after.deformations[0].params.curvature_deg_per_bp == pytest.approx(360 / 960)
    assert not junction_errors(after)


def test_attached_ring_retains_original_turn_and_connections(rail, monkeypatch):
    from backend.core import scaffold_connectivity

    _, request = rail
    preview = part_phase_join.preview(request, include_display=False)
    part_phase_join.apply(request.model_copy(update={'preview_token': preview['preview_token']}))
    before = state.get_or_404()
    original = scaffold_connections(before)
    assert len(original) == 16
    wraps = set(periodic_edges(before))
    assert len(wraps) == 16
    assert all(a[0] == b[0] and a[2] == b[2] and
               (a[1], b[1]) == ((927, 0) if a[2] == 'FORWARD' else (0, 927))
               for a, b in wraps)
    monkeypatch.setattr(scaffold_connectivity, 'add_connectivity',
                        lambda *a, **kw: pytest.fail('Unexpected full nucleotide solve'))
    proposal = preview_auto_scaffold('seamed')
    assert not proposal['revolute_adjustments']
    assert before == state.get_or_404()
    auto_scaffold_seamed_endpoint(RoutingConfirmation(**proposal['confirmation']))
    routed = state.get_or_404()
    assert routed.feature_log[-1].params['connection_routing'] == 5
    assert len(routed.scaffolds()) == 1 and not routed.scaffolds()[0].circular
    assert routed.deformations == before.deformations
    assert routed.cluster_transforms == before.cluster_transforms
    assert routed.forced_ligations == before.forced_ligations
    assert scaffold_connections(routed) == original | wraps
    assert [s for s in routed.strands if not s.is_scaffold] == [
        s for s in before.strands if not s.is_scaffold]
    for check in (domain_order_errors, occupancy_errors, junction_errors, scaffold_routing_invariants):
        assert not check(routed)
    # Unversioned/older calls retain the independent group requirement.
    with pytest.raises(ValueError, match='separate scaffold routing group'):
        bind_scaffold_caps(before, routed, 'auto-scaffold-seamed')
    reopened = Design.model_validate_json(routed.model_dump_json())
    proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    again = editor.auto_scaffold()
    assert again.strands == routed.strands
    assert again.crossovers == routed.crossovers


def test_track_contraction_does_not_merge_multiple_ports_on_one_helix():
    from backend.core.revolute_track_router import contract

    a, b, c, d = [('rim', i, 'FORWARD') for i in (2, 7, 11, 19)]
    edges = [(a, d), (d, a), (b, c)]
    track, exits, entries = contract([a, b, c, d], edges, {2})
    assert track[a] == track[d]
    assert len({track[a], track[b], track[c]}) == 3
    assert len(entries) == len(exits) == 2


def test_nonperiodic_ring_is_rejected_before_mutation():
    from fastapi import HTTPException
    from backend.api.routes_revolute import RevoluteRequest, create_revolute
    from backend.core.part_history_contract import create_empty_part

    with editor.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            state.load_design(create_empty_part('Unmatched ring', 'SQUARE'))
            cells = [(i, j) for i in range(4) for j in range(4)]
            create_revolute(RevoluteRequest(cells=cells, radius_nm=50))
            d = editor.extrude_segment([(i+12, j) for i, j in cells], 240, 0,
                                      ligate_adjacent=False, separate_fresh_extrusions=False)
            from backend.core.phase_join import PhaseJoinRequest
            body = PhaseJoinRequest(
                method='phase_join', fixed_cluster_id=d.cluster_transforms[0].id,
                moving_cluster_id=d.cluster_transforms[1].id, attachment_bp=464,
                side_face='column-', end_face='start', corner_depth=2,
                intersection_angle_deg=35, expected_design_id=d.id, expected_revision=state.revision())
            preview = part_phase_join.preview(body, include_display=False)
            assert preview['valid'], preview['errors']
            part_phase_join.apply(body.model_copy(update={'preview_token': preview['preview_token']}))
            before = state.get_or_404().model_dump_json()
            with pytest.raises(HTTPException, match='lattice-periodic'):
                preview_auto_scaffold('seamed')
            assert state.get_or_404().model_dump_json() == before
        finally:
            _skip_geometry.reset(token)


def test_additional_seams_reconnect_both_sides_of_the_cut():
    from collections import defaultdict
    from backend.core.revolute_track_router import _interleaved

    path = list(range(16))
    edges = [(1, 9), (8, 2), (4, 13), (12, 5), (6, 8), (7, 7)]
    swaps = {(0, 1): (0, 1), (2, 3): (2, 3)}
    assert _interleaved(path, edges, swaps, [], defaultdict(int)) == ((0, 1), (2, 3))
    assert _interleaved(path, edges, swaps, [4], defaultdict(int)) is None
