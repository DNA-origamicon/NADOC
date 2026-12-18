"""Continuous registration preserves the native directed pairs and the rigid beam."""

from types import SimpleNamespace

import numpy as np
import pytest

from backend.api import state
from backend.api.part_phase_join import replay
from backend.api.routes_cluster_join import apply, preview
from backend.core import phase_join_search as search
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.models import Design
from backend.core.phase_join import registration
from backend.core.phase_join_azimuth import centered_offset, ports, translated
from backend.core.phase_join_retry import BridgeSearchError
from backend.core.topology_integrity import domain_order_errors
from scripts.agent_structure_guard_worker import bounded_audit
from tests.test_phase_join import settings, verify_atoms
from tests.test_phase_join_angle import square as square
from tests.test_phase_join_honeycomb import honeycomb as honeycomb


def _square(square, **kwargs):
    cells = list(np.ndindex(4, 4))
    src = square(cells, cells, host_bp=321, stem_bp=321)
    return src, settings(src, corner_depth=2, attachment_bp=160, **kwargs)


@pytest.mark.parametrize("end,azimuth", [("start", 25.5), ("end", -25.5)])
def test_balance_signed_gaps_in_one_frame(square, end, azimuth):
    _, body = _square(
        square, end_face=end, azimuth_deg=azimuth, intersection_angle_deg=75
    )
    initial = registration(state.get_or_404(), body)
    offset = centered_offset(initial, body.attachment_bp)
    pose = translated(initial, offset)
    assert pose.pairs is initial.pairs
    assert pose.rotation is initial.rotation
    assert (pose.pivot, pose.shift, pose.roll) == (
        initial.pivot,
        initial.shift,
        initial.roll,
    )
    np.testing.assert_allclose(
        pose.hinge - initial.hinge, offset * initial.lateral, atol=1e-12
    )

    def gaps(plan):
        return np.array(
            [pair[2] * port.gap for pair, _, port in ports(plan, body.attachment_bp)]
        )

    before, after = gaps(initial), gaps(pose)
    assert max(abs(after)) < max(abs(before))
    assert max(after) == pytest.approx(-min(after))
    np.testing.assert_allclose(after - before, offset)
    with pytest.raises(ValueError, match="lateral"):
        translated(pose, offset)


def test_fallback_respects_drag_clean_and_refusal(monkeypatch, square):
    src, body = _square(square, azimuth_deg=20)
    plan = registration(src, body)
    calls = []
    original = object()

    def attempt(_src, _body, _seed, trial):
        calls.append(trial.lateral_offset_nm)
        if not trial.lateral_offset_nm:
            return original, False
        raise AssertionError("unnecessary shift")

    monkeypatch.setattr(search, "_at_registration", attempt)
    assert search.search(src, body, "seed", plan) is original
    assert calls == [0]
    calls.clear()

    def refuse(_src, _body, _seed, trial):
        calls.append(trial.lateral_offset_nm)
        raise BridgeSearchError(
            "shift failed" if trial.lateral_offset_nm else "original failure"
        )

    monkeypatch.setattr(search, "_at_registration", refuse)
    with pytest.raises(BridgeSearchError, match="original failure"):
        search.search(src, body.model_copy(update={"drag_preview": True}), None, plan)
    assert calls == [0]
    calls.clear()
    with pytest.raises(BridgeSearchError, match="original failure"):
        search.search(src, body, "seed", plan)
    mid = centered_offset(plan, body.attachment_bp)
    assert calls == pytest.approx([0, mid, mid - 0.15, mid + 0.15, 0, 0, 0, 0])


def test_unresolved_contacts_keep_original_and_bound_refinements(monkeypatch, square):
    src, body = _square(square, azimuth_deg=-20)
    plan = registration(src, body)
    calls = []

    def contacting(_src, _body, _seed, trial):
        calls.append(trial.lateral_offset_nm)
        return trial, True

    monkeypatch.setattr(search, "_at_registration", contacting)
    assert search.search(src, body, "seed", plan) is plan
    assert len(set(calls)) == len(calls) <= 36


def test_skew_screen_covers_neighbor_past_its_own_tail():
    from backend.core.phase_join_ik import _skew_reach
    from backend.core.phase_miter import RISE

    # The fixed neighbor has no fitted tail at this station. The atom
    # projections on *both* bundle axes must include it in the search.
    plan = SimpleNamespace(
        hinge=np.zeros(3),
        center=np.zeros(3),
        rotation=np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]),
    )
    atom = np.broadcast_to([0.0, -31 * RISE, 56 * RISE], (22, 3))
    host, stem = _skew_reach({("s", 10, "FORWARD"): (atom, 0)}, {"s"}, plan, 10)
    assert host > 31 and stem > 46


def _directions(src, saved, plan):
    starts = {
        (d.helix_id, s.is_scaffold): d.direction for s in src.strands for d in s.domains
    }
    pairs = {(h.id, s.id): side for h, s, side, _, _ in plan.pairs}
    seen = set()
    assert not domain_order_errors(saved)
    for strand in saved.strands:
        if len(strand.domains) == 1:
            continue
        a, b = strand.domains
        for d in (a, b):
            assert d.direction == starts[d.helix_id, strand.is_scaffold]
        key = (a.helix_id, b.helix_id)
        arriving = key in pairs
        if not arriving:
            key = key[::-1]
        side = pairs[key]
        assert (a.end_bp > a.start_bp) == ((side if arriving else -plan.stem_sign) > 0)
        assert (b.end_bp > b.start_bp) == ((plan.stem_sign if arriving else -side) > 0)
        seen.add((key, strand.is_scaffold, arriving))
    assert len(seen) == len(backbone_continuation_edges(saved)) == 2 * len(pairs)
    for key, role, arriving in seen:
        assert (key, not role, not arriving) in seen


@pytest.mark.slow
@pytest.mark.parametrize("honeycomb", [321], indirect=True)
def test_honeycomb_shift_apply_and_cold_replay(honeycomb, monkeypatch):
    body = settings(
        honeycomb,
        side_face="hc-6",
        corner_depth=2,
        attachment_bp=160,
        azimuth_deg=-25,
        intersection_angle_deg=85,
    )
    _check_shift(honeycomb, body, monkeypatch, refined=True)


@pytest.mark.slow
@pytest.mark.parametrize("azimuth,beam,refined", [(20, 90, False), (-40, 95, True)])
def test_square_shift_apply_and_cold_replay(
    square, monkeypatch, azimuth, beam, refined
):
    src, body = _square(square, azimuth_deg=azimuth, intersection_angle_deg=beam)
    _check_shift(src, body, monkeypatch, refined)


def _check_shift(src, body, monkeypatch, refined):
    initial = registration(src, body)
    report = preview(body)
    assert report["valid"], report.get("errors")
    offset = report["lateral_offset_nm"]
    assert offset and report["roll_deg"] == initial.roll
    center = centered_offset(initial, body.attachment_bp)
    if refined:
        assert (
            min(abs(offset - x) for x in (center, center - 0.15, center + 0.15)) > 1e-6
        )
    else:
        assert offset == pytest.approx(center)

    def no_search(*args):
        pytest.fail("Apply or replay repeated the registration search")

    monkeypatch.setattr(search, "_at_registration", no_search)
    result = apply(body.model_copy(update=dict(preview_token=report["preview_token"])))[
        "join"
    ]
    assert result["cuts"] == report["cuts"] and result["lateral_offset_nm"] == offset
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    params = saved.feature_log[-1].params
    assert params["phase_join_version"] >= 21 and params["lateral_offset_nm"] == offset
    assert "Lateral" in saved.feature_log[-1].label
    rebuilt, _ = replay(src, params)
    assert rebuilt.cluster_transforms == saved.cluster_transforms
    _directions(src, rebuilt, initial)
    assert bounded_audit(saved, document=True)["status"] == "verified"
    for invalid in (True, 0, float("nan"), float("inf"), offset + 0.1):
        with pytest.raises(ValueError):
            replay(src, params | {"lateral_offset_nm": invalid})
    with pytest.raises(ValueError, match="unsupported"):
        replay(src, {k: v for k, v in params.items() if k != "lateral_offset_nm"})
    verify_atoms(saved)


def test_skew_station_fallback_replays_only_selected_fit(square, monkeypatch):
    src, body = _square(square, azimuth_deg=15.25)
    solve = search._at_registration

    def require_station(design, request, seed, plan):
        if not plan.station_offset_nm:
            raise BridgeSearchError("No fit at the nominal station")
        return solve(design, request, seed, plan)

    monkeypatch.setattr(search, "_at_registration", require_station)
    report = preview(body)
    assert report["valid"], report.get("errors")
    assert 0 < abs(report["station_offset_nm"]) <= 0.01
    apply(body.model_copy(update=dict(preview_token=report["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    params = saved.feature_log[-1].params
    assert params["station_offset_nm"] == report["station_offset_nm"]
    rebuilt, _ = replay(src, params)
    assert rebuilt.cluster_transforms == saved.cluster_transforms
    _directions(src, rebuilt, registration(src, body))
    assert bounded_audit(saved, document=True)["status"] == "verified"
    for invalid in (True, 0, float("nan"), 0.011):
        with pytest.raises(ValueError):
            replay(src, params | {"station_offset_nm": invalid})
