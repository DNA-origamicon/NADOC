"""AutoStaple must release the two duplex arms of each fitted Join staple."""

from collections import Counter

import numpy as np
import pytest

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import apply, preview
from backend.api.routes_scaffold_routing import (
    RoutingConfirmation,
    preview_auto_scaffold,
    auto_scaffold_seamed_endpoint,
)
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.crossover_positions import (
    all_valid_crossover_sites,
    scaffold_seam_positions,
)
from backend.core.models import Design, LatticeType
from backend.core.phase_join_insert import rebuild
from backend.core.staple_length_limit import staple_lengths
from backend.core.topology_integrity import (
    forced_edge,
    junction_errors,
    occupancy_errors,
)
from scripts.agent_structure_guard import audit
from tests.test_phase_join import inspect_residual, make_inputs, settings
from tests.test_phase_join_honeycomb import honeycomb  # noqa: F401


def _join(source, **kwargs):
    req = settings(source, **kwargs)
    info = preview(req)
    assert info["valid"], info["errors"]
    apply(req.model_copy(update={"preview_token": info["preview_token"]}))
    return state.get_or_404()


def _sites(design):
    return {
        (*sorted((x.half_a.helix_id, x.half_b.helix_id)), x.half_a.index)
        for x in design.crossovers
        if x.process_id == "auto_crossover"
    }


def _site_bounds(before, after, tick):
    # A carrier can now share a bow with an ordinary strand. Check eligibility
    # against the input coverage, independent of the final nick locations.
    covered = {(d.helix_id, bp) for s in before.staples() for d in s.domains
               for bp in range(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp) + 1)}
    anchors = {e for link in before.forced_ligations for e in forced_edge(link)}
    anchors.update(e for edge in backbone_continuation_edges(before) for e in edge)
    free = set()
    for s in after.strands:
        if s.is_scaffold or any(
            (d.helix_id, d.end_bp, d.direction.value) in anchors for d in s.domains
        ):
            continue
        for d in s.domains:
            lo, hi = sorted((d.start_bp, d.end_bp))
            free.update((d.helix_id, bp) for bp in range(lo, hi + 1))
    seams = scaffold_seam_positions(before)
    complete, allowed = set(), set()
    for site in all_valid_crossover_sites(before):
        a, b = sorted((site["helix_a_id"], site["helix_b_id"]))
        bp = site["index"]
        cut = bp if bp % tick == 0 else bp + 1
        if any(abs(cut - 1 - sp) <= tick for h in (a, b) for sp in seams.get(h, ())):
            continue

        # Already nicked terminal segments can support a bow with just
        # two occupied bases. Complete ticks must always be routed.
        next_bp = bp + 1 if bp == cut else bp - 1
        if all((h, i) in covered for h in (a, b) for i in (bp, next_bp)):
            allowed.add((a, b, bp))

        def available(h, step):
            start = cut if step == 1 else cut - 1
            if start != bp and (h, start) not in free:
                return True
            return all((h, start + step * i) in free for i in range(tick))

        if all(available(h, step) for h in (a, b) for step in (-1, 1)):
            complete.add((a, b, bp))
    return complete, allowed


def _check(before, after):
    assert not junction_errors(after) and not occupancy_errors(after)
    assert [s.domains for s in before.scaffolds()] == [
        s.domains for s in after.scaffolds()
    ]
    assert before.helices == after.helices
    assert before.forced_ligations == after.forced_ligations
    assert backbone_continuation_edges(before) == backbone_continuation_edges(after)
    assert all(x in after.crossovers for x in before.crossovers)
    if before.forced_ligations:
        rebuild(after, after.forced_ligations, verify=True)
    host, stem = [set(c.helix_ids) for c in before.cluster_transforms]
    tick = 7 if before.lattice_type == LatticeType.HONEYCOMB else 8
    sites = _sites(after)
    complete, allowed = _site_bounds(before, after, tick)
    assert complete <= sites <= allowed
    anchors = {e for link in before.forced_ligations for e in forced_edge(link)}
    anchors.update(e for edge in backbone_continuation_edges(before) for e in edge)
    for xo in after.crossovers:
        if xo.process_id == "auto_crossover":
            for half in (xo.half_a, xo.half_b):
                assert (half.helix_id, half.index, half.strand.value) not in anchors
    assert all((a in stem) == (b in stem) for a, b, _ in sites)
    assert after.feature_log[-1].params["join_staple_routing"] == 2
    counts = Counter(hid for a, b, _ in sites for hid in (a, b))
    assert counts.keys() == host | stem
    return sum(counts[h] for h in host) // 2, sum(counts[h] for h in stem) // 2


@pytest.mark.slow
def test_square_shallow_join_after_seamed_scaffold():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            _join(make_inputs(stem_bp=129), corner_depth=1)
            confirm = preview_auto_scaffold("seamed")["confirmation"]
            auto_scaffold_seamed_endpoint(RoutingConfirmation(**confirm))
            before = state.get_or_404()
            assert len(before.scaffolds()) == 1 and len(before.forced_ligations) == 48
            after = editor.full_autostaple()
            bar, stem = _check(before, after)
            # Previously 542 and 52. Test both halves of the fixed bar.
            assert bar >= 600 and stem >= 510
            bar_axes = {h.id for h in after.helices if h.phase_miter_right}
            sites = [i for a, b, i in _sites(after) if {a, b} & bar_axes]
            assert min(sites) < 64 < max(sites)
            assert _sites(editor.full_autostaple()) == _sites(after)
    finally:
        _skip_geometry.reset(token)


@pytest.mark.parametrize(
    "depth,angle,end", [(0.5, 90, "start"), (1.5, 105.38, "start"), (2, 74.625, "end")]
)
def test_honeycomb_full_and_residual_routing(honeycomb, depth, angle, end):  # noqa: F811
    before = _join(
        honeycomb,
        side_face="hc-6",
        corner_depth=depth,
        intersection_angle_deg=angle,
        end_face=end,
    )
    after = editor.full_autostaple(max_staple_length=60)
    bar, stem = _check(before, after)
    assert bar >= 150 and stem >= 130
    assert max(staple_lengths(after)[0].values()) <= 60
    reopened = Design.model_validate_json(after.model_dump_json())
    # At half-depth all twelve forced links are the recorded through inserts.
    # Inspect the high fraction and replay the complete process in that case.
    review = inspect_residual(reopened) if depth == 0.5 else audit(reopened)
    assert review["status"] == "verified"
    assert _sites(reopened) == _sites(after)


def test_region_keeps_unselected_residual_staples_on_adjacent_bundles():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            points = list(np.ndindex(4, 4))
            before = _join(
                make_inputs(points, points, stem_origin=4, stem_bp=129), corner_depth=1
            )
            stem = set(before.cluster_transforms[1].helix_ids)
            selected = set(before.cluster_transforms[0].helix_ids)
            selected.difference_update(
                h.id for h in before.helices if h.phase_miter_right
            )
            after = editor.full_autostaple(
                region=[dict(helix_id=h, lo_bp=0, hi_bp=63) for h in sorted(selected)]
            )
            kept = [
                s
                for s in before.strands
                if not s.is_scaffold
                and not any(
                    d.helix_id in selected and min(d.start_bp, d.end_bp) <= 63
                    for d in s.domains
                )
            ]
            assert any(any(d.helix_id in stem for d in s.domains) for s in kept)
            assert _sites(after)
            assert all(after.find_strand(s.id).domains == s.domains for s in kept)
            assert all((a in stem) == (b in stem) for a, b, _ in _sites(after))
            assert not junction_errors(after)
            full = editor.full_autostaple()
            assert all((a in stem) == (b in stem) for a, b, _ in _sites(full))
            assert not junction_errors(full)
    finally:
        _skip_geometry.reset(token)
