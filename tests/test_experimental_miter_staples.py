"""Native Experimental routing from Corner and Join through recorded replay."""

import numpy as np
import pytest

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_scaffold_routing import (
    preview_auto_scaffold,
    auto_scaffold_seamed_endpoint,
    RoutingConfirmation,
)
from backend.core.experimental_autostaple import (
    ExperimentalAutostaple,
    retain_boundary,
    length_report,
)
from backend.core.models import Design, LatticeType
from backend.core.staple_length_limit import staple_lengths
from backend.core.topology_integrity import junction_errors, occupancy_errors
from backend.core.validator import validate_design
from scripts.agent_structure_guard import audit
from tests.test_corner_arm_routing import cut, moving_ids, seams
from tests.test_experimental_autostaple import coverage
from tests.test_phase_join import make_inputs
from tests.test_phase_join_autostaple import _join, _sites
from tests.test_phase_join_honeycomb import honeycomb  # noqa: F401


def check(source, after):
    assert coverage(source) == coverage(after)
    assert source.helices == after.helices
    assert source.forced_ligations == after.forced_ligations
    assert seams(source) == seams(after)
    assert [s.domains for s in source.scaffolds()] == [
        s.domains for s in after.scaffolds()
    ]
    assert not junction_errors(after) and not occupancy_errors(after)
    assert not any(
        "nicked at crossover" in r.message
        for r in validate_design(after).results
        if not r.ok
    )
    params = after.feature_log[-1].params
    assert params["experimental_nicks"] == (4 if "experimental" in params else 3)
    assert max(staple_lengths(after)[0].values()) <= 60


def test_square_patterns():
    a, b = (ExperimentalAutostaple(crossover_repeat_bp=64, pattern=p) for p in (0, 1))
    for lower in range(-128, 128):
        assert retain_boundary(lower, a) != retain_boundary(lower, b)
        assert retain_boundary(lower, a) == retain_boundary(lower + 64, a)
        assert retain_boundary(lower, a) != retain_boundary(lower + 32, a)


def test_minimum_precedes_clearance_on_consecutive_ticks():
    from backend.core.experimental_nicks import _partition
    from types import SimpleNamespace
    from backend.core.models import Direction

    # An end followed by eight-base domains. Previously the first cut left
    # a 10 nt fragment to avoid cutting inside an eight-base domain.
    spans = [17, 8, 8, 8, 8, 8, 8]
    path = SimpleNamespace(
        domains=[
            SimpleNamespace(
                helix_id=str(i), direction=Direction.FORWARD, start_bp=0, end_bp=n - 1
            )
            for i, n in enumerate(spans)
        ]
    )

    def lengths(version):
        cuts = _partition(
            path,
            {},
            ExperimentalAutostaple(crossover_repeat_bp=32),
            60,
            version=version,
            seams={},
        )
        return np.diff([0, *sorted(c[0] for c in cuts), sum(spans)])

    assert min(lengths(1)) < 21
    assert min(lengths(2)) >= 21
    assert max(lengths(2)) <= 60


@pytest.mark.parametrize("start,end", [(0, 7), (7, 0)])
def test_eight_base_cut_avoids_scaffold_double_crossover(start, end):
    from types import SimpleNamespace
    from backend.core.experimental_nicks import _candidates
    from backend.core.models import Direction

    domain = SimpleNamespace(
        helix_id="h",
        start_bp=start,
        end_bp=end,
        direction=Direction.FORWARD if start < end else Direction.REVERSE,
    )
    path = SimpleNamespace(domains=[domain])
    assert [n for n, cut, _ in _candidates(path, {}, {"h": {3, 4}}) if cut] == [3, 5]


@pytest.mark.slow
def test_oblique_square_join_can_meet_both_limits_at_full_density():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            editor.create_bundle(
                [(r, c + 1) for r, c in np.ndindex(4, 6)],
                240,
                lattice=LatticeType.SQUARE,
            )
            source = editor.extrude_segment(
                [(r, c + start) for start in (9, 12) for r, c in np.ndindex(4, 3)],
                168,
                0,
            )
            _join(
                source,
                attachment_bp=119,
                corner_depth=1,
                quarter_turns=2,
                intersection_angle_deg=69.6,
            )
            confirm = preview_auto_scaffold("seamed")["confirmation"]
            auto_scaffold_seamed_endpoint(RoutingConfirmation(**confirm))
            before = state.get_or_404()
            standard = editor.full_autostaple()
            check(before, standard)
            assert min(staple_lengths(standard)[0].values()) >= 21
            assert "experimental" not in standard.feature_log[-1].params
            after = editor.full_autostaple(experimental={}, max_staple_length=60)
            check(before, after)
            assert _sites(after) == _sites(standard)
            assert min(staple_lengths(after)[0].values()) >= 21
    finally:
        _skip_geometry.reset(token)


def test_square_join_folding_order_uses_local_lattice_period():
    from backend.api.routes_clusters import PatchClusterBody, update_cluster
    from backend.core.folding_order_routing import ClusterCrossoverPolicy

    with editor.scratch_session(LatticeType.SQUARE):
        footprint = list(np.ndindex(4, 4))
        joined = _join(make_inputs(footprint, footprint, stem_bp=129), corner_depth=1)
        crossbar, stem = joined.cluster_transforms
        for stage, cluster in enumerate((crossbar, stem), 1):
            update_cluster(cluster.id, PatchClusterBody(folding_order=stage))
        policy = ClusterCrossoverPolicy(
            state.get_or_404(),
            ExperimentalAutostaple(crossover_repeat_bp=32, folding_order=True),
        )
        assert retain_boundary(31, policy, helix_ids=crossbar.helix_ids[:2])
        assert not retain_boundary(63, policy, helix_ids=crossbar.helix_ids[:2])
        assert retain_boundary(63, policy, helix_ids=stem.helix_ids[:2])
        assert retain_boundary(
            63, policy, helix_ids=(crossbar.helix_ids[0], stem.helix_ids[0])
        )


@pytest.mark.parametrize("method", ["phase", "routed"])
def test_corner_standard_network_loops_and_replay(method):
    with editor.scratch_session(LatticeType.SQUARE):
        cut(method)
        source = editor.auto_scaffold()
        standard = editor.full_autostaple()
        after = editor.full_autostaple(experimental={}, max_staple_length=60)
        check(source, after)
        assert _sites(standard) == _sites(after)
        assert after.feature_log[-1].params["experimental"]["crossover_repeat_bp"] == 32
        reopened = Design.model_validate_json(after.model_dump_json())
        if method == "routed":
            # The conventional Corner intentionally joins both arms by forced
            # ligations. Inspect this regression fixture and replay in memory.
            from scripts.agent_bond_review import bond_report
            from scripts.agent_structure_guard_worker import bounded_audit

            report = bond_report(reopened)["report"]
            assert report["reason_codes"] == ["FORCED_JUNCTION_FRACTION_GT_20_PERCENT"]
            assert report["geometry"]["complete"]
            assert report["counts"]["unmatched_forced_records"] == 0
            moving = moving_ids(reopened)
            assert len(reopened.forced_ligations) == 32
            assert all(
                (f.three_prime_helix_id in moving) != (f.five_prime_helix_id in moving)
                for f in reopened.forced_ligations
            )
            proof = bounded_audit(reopened, document=True)
        else:
            proof = audit(reopened)
        assert proof["status"] == "verified"


@pytest.mark.parametrize("method", ["phase", "routed"])
def test_honeycomb_corner_defaults(method):
    from backend.api.routes_corner import (
        ApplyMiter,
        apply_phase_miter,
        CreateCornerRequest,
        create_corner,
    )
    from tests.conftest import SIX_HB_CELLS

    with editor.scratch_session(LatticeType.HONEYCOMB):
        editor.create_bundle(
            SIX_HB_CELLS, 168, lattice=LatticeType.HONEYCOMB, ligate_adjacent=False
        )
        d, revision = state.copy_for_persist()
        args = dict(
            cluster_id=d.cluster_transforms[0].id,
            position_bp=84,
            angle_deg=60,
            direction_deg=0,
            expected_design_id=d.id,
            expected_revision=revision,
        )
        if method == "phase":
            apply_phase_miter(ApplyMiter(**args, assignment="TT"))
        else:
            create_corner(CreateCornerRequest(**args))
        source = editor.auto_scaffold()
        standard = editor.full_autostaple()
        after = editor.full_autostaple(experimental={}, max_staple_length=60)
        check(source, after)
        assert _sites(standard) == _sites(after)
        assert after.feature_log[-1].params["experimental"]["crossover_repeat_bp"] == 21


@pytest.mark.slow
def test_dense_square_join_keeps_crossovers_and_balances_lengths():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            _join(make_inputs(stem_bp=129), corner_depth=1)
            confirm = preview_auto_scaffold("seamed")["confirmation"]
            auto_scaffold_seamed_endpoint(RoutingConfirmation(**confirm))
            source = state.get_or_404()
            standard = editor.full_autostaple()
            lengths = lambda d: list(staple_lengths(d)[0].values())
            assert max(lengths(standard)) <= 60
            after = editor.full_autostaple(experimental={}, max_staple_length=60)
            check(source, after)
            assert _sites(standard) == _sites(after)
            assert max(lengths(after)) <= 60
            assert sum(n < 21 for n in lengths(after)) <= sum(
                n < 21 for n in lengths(standard)
            )
            alternate = editor.full_autostaple(
                experimental=dict(crossover_repeat_bp=64, pattern=1),
                max_staple_length=60,
            )
            check(source, alternate)
            assert 0 < len(_sites(alternate)) < len(_sites(after))
            assert all(
                ((bp - int(bp % 8 == 0)) // 32) % 2 == 1
                for _, _, bp in _sites(alternate)
            )
    finally:
        _skip_geometry.reset(token)


def test_honeycomb_join_counts_inserts_and_replays(honeycomb):  # noqa: F811
    source = _join(
        honeycomb, side_face="hc-6", corner_depth=1.5, intersection_angle_deg=105.38
    )
    standard = editor.full_autostaple()
    after = editor.full_autostaple(experimental={}, max_staple_length=60)
    check(source, after)
    assert _sites(standard) == _sites(after)
    assert after.feature_log[-1].params["experimental"]["crossover_repeat_bp"] == 21
    from collections import Counter

    assert length_report(after)["staple_lengths"] == Counter(
        staple_lengths(after)[0].values()
    )
    assert (
        audit(Design.model_validate_json(after.model_dump_json()))["status"]
        == "verified"
    )
    alternate = editor.full_autostaple(
        experimental=dict(crossover_repeat_bp=42), max_staple_length=60
    )
    check(source, alternate)
    assert all(
        ((bp - int(bp % 7 == 0)) // 21) % 2 == 0 for _, _, bp in _sites(alternate)
    )


def test_join_region_keeps_other_staples(honeycomb):  # noqa: F811
    from tests.test_region_autostaple import _region, _touching, _staples

    source = _join(
        honeycomb, side_face="hc-6", corner_depth=1.5, intersection_angle_deg=105.38
    )
    before = editor.full_autostaple(experimental={}, max_staple_length=60)
    region = _region(before, lo=0, hi=75)
    inside = _touching(before, region)
    staples = _staples(before)
    assert 0 < len(inside) < len(staples)
    after = editor.full_autostaple(region=region, experimental={}, max_staple_length=60)
    check(source, after)
    routed = _staples(after)
    for sid in staples.keys() - inside:
        assert routed[sid] == staples[sid]
