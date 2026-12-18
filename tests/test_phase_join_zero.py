"""Zero-depth interfaces through public Join and Brace preview/apply."""

import pytest
from backend.api import state, headless_build as editor
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import preview, apply
from backend.core.models import LatticeType, Design
from backend.core.topology_integrity import (
    forced_edge,
    junction_errors,
    occupancy_errors,
)
from backend.core.scaffold_connections import scaffold_connections
from tests.test_phase_join import make_inputs, settings
from tests.test_brace import source, request as brace_request


@pytest.fixture
def square():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            yield
    finally:
        _skip_geometry.reset(token)


def check(body, expected):
    from backend.api.part_join_command import build

    before = state.get_or_404()
    p = preview(body)
    assert p["valid"], p["errors"]
    assert p["native_preview"]
    assert before == state.get_or_404()
    apply(body.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert not any(h.miter_lanes for h in saved.helices)
    assert not junction_errors(saved) and not occupancy_errors(saved)
    scaffold = scaffold_connections(saved)
    assert len(scaffold) == expected
    assert len({forced_edge(f) for f in saved.forced_ligations} - scaffold) == expected
    assert all(f.extra_bases for f in saved.forced_ligations)
    params = saved.feature_log[-1].params
    replayed, _ = build(before, params)
    assert replayed.strands == saved.strands
    assert replayed.forced_ligations == saved.forced_ligations
    return saved


@pytest.mark.parametrize("angle,end", [(90, "start"), (57, "end")])
def test_zero_join(square, angle, end):
    cells = [(0, 0), (0, 1), (1, 0), (1, 1)]
    d = make_inputs(cells, cells)
    body = settings(d, corner_depth=0, intersection_angle_deg=angle, end_face=end)
    drag = preview(body.model_copy(update=dict(drag_preview=True)))
    assert drag["valid"] and drag["cylinders"]
    result = check(body, 4)
    host = set(d.cluster_transforms[0].helix_ids)
    for role in [result.scaffolds(), result.staples()]:
        for h in host:
            parts = [dm for s in role for dm in s.domains if dm.helix_id == h]
            assert sorted(
                bp
                for p in parts
                for bp in range(
                    min(p.start_bp, p.end_bp), max(p.start_bp, p.end_bp) + 1
                )
            ) == list(range(129))


def test_zero_brace(square):
    d = source("H")
    body = brace_request(d, "H", size=2)
    for site in body.sites:
        site.corner_depth = 0
    check(body, 8)


def test_zero_revolute_scaffold(square):
    from tests.test_phase_join_curve import source as curved
    from backend.api.routes_scaffold_routing import (
        RoutingConfirmation,
        auto_scaffold_seamed_endpoint,
        preview_auto_scaffold,
    )
    from backend.core.scaffold_invariants import scaffold_routing_invariants

    original, body = curved(2, 45)
    joined = check(body.model_copy(update={"corner_depth": 0}), 4)
    assert joined.deformations == original.deformations
    request = preview_auto_scaffold("seamed")
    auto_scaffold_seamed_endpoint(RoutingConfirmation(**request["confirmation"]))
    routed = state.get_or_404()
    assert len(routed.scaffolds()) == 1
    assert not scaffold_routing_invariants(routed)
    assert scaffold_connections(joined) <= scaffold_connections(routed)


def test_zero_multiwindow_history(square):
    from backend.api.part_join_command import build

    cells = [(row, col) for row in range(4) for col in range(4)]
    original = make_inputs(cells, cells)
    joined = check(settings(original, corner_depth=0), 16)
    params = joined.feature_log[-1].params
    with pytest.raises(ValueError, match="surface splice"):
        build(original, dict(params, surface_splices=params["surface_splices"][:-1]))
