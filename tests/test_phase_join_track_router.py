"""The 28 + 28 helix HC4 footprint must route through its recorded Join."""

import pytest
from fastapi import HTTPException

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import apply, preview
from backend.api.routes_scaffold_routing import (
    RoutingConfirmation,
    auto_scaffold_seamed_endpoint,
    preview_auto_scaffold,
)
from backend.core import join_scaffold_router
from backend.core.corner_scaffold_policy import (
    interior_scaffold_crossovers,
    unpaired_interior_crossovers,
)
from backend.core.models import Design, LatticeType
from backend.core.phase_miter_ports import port_intervals
from backend.core.scaffold_connections import scaffold_connections
from backend.core.scaffold_invariants import scaffold_routing_invariants
from backend.core.scaffold_safety import _has_backbone_edge
from backend.core.topology_integrity import junction_errors, occupancy_errors
from scripts.agent_structure_guard_worker import bounded_audit
from tests.test_phase_join import settings
from tests.test_scaffold_connections import _occupied


@pytest.fixture
def hc4():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.HONEYCOMB):
            # Match the original selection order and the two fresh extrusions.
            bar = [(r, c) for r in range(4) for c in range(2, 8)]
            bar.extend((r, 1) for r in range(4))
            stem = [(0, c) for c in range(13, 20, 2)]
            stem.extend((r, c) for r in range(1, 4) for c in range(13, 20))
            stem.extend((0, c) for c in (18, 16, 14))
            editor.create_bundle(
                bar, 244, lattice=LatticeType.HONEYCOMB, name="__e2e__hc4"
            )
            yield editor.extrude_segment(stem, 161, 0)
    finally:
        _skip_geometry.reset(token)


@pytest.mark.slow
@pytest.mark.parametrize(
    "depth,bonds,returns", [(2, 28, 0), (1.5, 22, 3), (0.5, 6, 11)]
)
def test_hc4_seamed(hc4, depth, bonds, returns, monkeypatch):
    body = settings(
        hc4,
        corner_depth=depth,
        side_face="hc-6",
        end_face="end",
        attachment_bp=121,
        intersection_angle_deg=66.5,
    )
    report = preview(body)
    assert report["valid"], report.get("errors")
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    before = state.get_or_404()
    connections = scaffold_connections(before)
    assert len(connections) == bonds
    assert len(before.crossovers) == returns

    with pytest.raises(HTTPException, match="Seamless end-only routing is infeasible"):
        preview_auto_scaffold("seamless")
    assert state.get_or_404() == before
    monkeypatch.setattr(
        join_scaffold_router,
        "milp",
        lambda *a, **kw: pytest.fail("Fell back to nucleotide solve"),
    )
    confirm = preview_auto_scaffold("seamed")["confirmation"]
    response = auto_scaffold_seamed_endpoint(RoutingConfirmation(**confirm))
    after = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert after.feature_log[-1].params["connection_routing"] == 3
    assert len(after.scaffolds()) == 1
    assert _occupied(before) <= _occupied(after)
    assert all(_has_backbone_edge(after, edge) for edge in connections)
    assert after.cluster_transforms == before.cluster_transforms
    assert after.forced_ligations == before.forced_ligations
    assert all(x in after.crossovers for x in before.crossovers)
    assert [s for s in before.strands if not s.is_scaffold] == [
        s for s in after.strands if not s.is_scaffold
    ]
    assert not (
        junction_errors(after)
        or occupancy_errors(after)
        or scaffold_routing_invariants(after)
        or unpaired_interior_crossovers(after)
    )
    assert any("additional paired seams" in warning for warning in response["warnings"])
    if depth == 2:
        assert len(interior_scaffold_crossovers(after)) == 40
    ports = {h.id: port_intervals(h) for h in before.helices}
    for xo in after.crossovers:
        for half in (xo.half_a, xo.half_b):
            assert all(
                not lo - 14 <= half.index <= hi + 14 for lo, hi in ports[half.helix_id]
            )
    assert bounded_audit(after)["commands"] == 4
    again = editor.auto_scaffold()
    assert again.strands == after.strands and again.crossovers == after.crossovers


def test_exchange_splices_two_loops_without_relaxing_preference():
    from backend.core.phase_join_track_router import _circuit

    turns = {(0, 1): (0, 0), (1, 0): (0, 1), (2, 3): (0, 2), (3, 2): (0, 3)}
    swaps = {(1, 2): (4, 5)}
    result = _circuit(4, turns, swaps, {0}, 2, {(0, 1): 5, (0, 2): 2})
    assert result == ([0, 1, 2, 3, 4, 5], False)


def test_disconnected_turns_and_swaps_cannot_pass():
    from backend.core.phase_join_track_router import _circuit

    turns = {(0, 1): (0, 0), (1, 0): (0, 1), (2, 3): (0, 2), (3, 2): (0, 3)}
    swaps = {(0, 1): (4, 5)}
    assert _circuit(4, turns, swaps, set(), 2, {(0, 0): 1, (0, 1): 2}) is None


def test_hc4_depth_one_lacks_stem_returns_before_autoscaffold(hc4):
    body = settings(
        hc4,
        corner_depth=1,
        side_face="hc-6",
        end_face="end",
        attachment_bp=121,
        intersection_angle_deg=66.5,
    )
    report = preview(body)
    assert not report["valid"]
    assert "No complete set of legal adjacent scaffold returns" in report["errors"][0]
    assert state.get_or_404() == hc4
