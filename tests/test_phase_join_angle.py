"""Complementary oblique T-bar geometry and the recorded preview/apply contract."""

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import apply, preview
from backend.core.models import Design, LatticeType
from backend.core.phase_join import registration
from backend.core.phase_join_angle import Beam, PITCH, RISE
from backend.core.topology_integrity import junction_errors, occupancy_errors
from tests.test_phase_join import make_inputs, settings, verify_atoms


@pytest.mark.parametrize("depth,span", [(1, 6), (2, 8), (4, 8), (5, 12)])
def test_common_point_on_every_axis(depth, span):
    # Coordinates in the section normal and forward axis from the face pivot.
    for t in [5, 43.7, 60, 89.99, 90, 105.38, 137, 175]:
        beam = Beam.at(t, span, depth)
        e = np.array([beam.sine, beam.cosine])
        row = np.array([-beam.cosine, beam.sine])
        origin = np.array([-beam.inset, -beam.shift(beam.inset)])
        for side in (1, -1):
            flank = beam.flank(side)
            for layer in range(depth):
                travel = layer * PITCH * np.tan(np.deg2rad(flank.angle / 2))
                host = [
                    -beam.inset + layer * PITCH,
                    -side * (flank.host * RISE + flank.host_residual + travel),
                ]
                stem = (
                    origin
                    - side * (beam.radius + layer * PITCH) * row
                    + (flank.stem * RISE - flank.stem_residual + travel) * e
                )
                np.testing.assert_allclose(host, stem, rtol=0, atol=1e-10)


@pytest.fixture
def square():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            yield make_inputs
    finally:
        _skip_geometry.reset(token)


@pytest.mark.parametrize(
    "angle,depth,face,end",
    [
        (75, 2, "row+", "start"),
        (105.38, 1, "column-", "end"),
        (90.05, 1, "row-", "start"),
    ],
)
def test_angle_preview_apply_reopen(square, angle, depth, face, end):
    from scripts.agent_structure_guard_worker import bounded_audit
    from backend.api.part_phase_join import replay

    positions = list(np.ndindex(4, 4))
    source = square(positions, positions)
    body = settings(
        source,
        intersection_angle_deg=angle,
        corner_depth=depth,
        side_face=face,
        end_face=end,
    )
    plan = registration(source, body)
    assert np.dot(plan.rotation[:, 2] * plan.stem_sign, [0, 0, 1]) == pytest.approx(
        np.cos(np.deg2rad(angle))
    )
    report = preview(body)
    assert report["valid"], report.get("errors")
    assert report["intersection_angle_deg"] == angle
    checked = body.model_copy(update={"preview_token": report["preview_token"]})
    with pytest.raises(HTTPException) as exc:
        apply(checked.model_copy(update={"intersection_angle_deg": angle + 0.01}))
    assert exc.value.status_code == 409
    token = _skip_geometry.set(False)
    try:
        result = apply(checked)
    finally:
        _skip_geometry.reset(token)
    assert (
        result["nucleotides_compact"] == report["native_preview"]["nucleotides_compact"]
    )
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    params = saved.feature_log[-1].params
    assert params["intersection_angle_deg"] == angle
    assert params["phase_join_version"] == 7
    assert {h.phase_miter.angle_deg for h in saved.helices if h.phase_miter} == {
        angle,
        180 - angle,
    }
    assert not (junction_errors(saved) or occupancy_errors(saved))
    assert bounded_audit(saved, document=True)["status"] == "verified"
    with pytest.raises(ValueError):
        replay(source, params | {"intersection_angle_deg": angle + 1})


def test_acute_join_requires_sufficient_stock(square):
    source = square()
    for t in [5, 175]:
        result = preview(settings(source, intersection_angle_deg=t))
        assert not result["valid"] and "preview_token" not in result


@pytest.mark.slow
@pytest.mark.parametrize("angle,depth", [(105, 4), (105.38, 2)])
def test_viewport_atomistic_screen(square, angle, depth):
    source = square()
    body = settings(source, intersection_angle_deg=angle, corner_depth=depth)
    report = preview(body)
    assert report["valid"], report.get("errors")
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    verify_atoms(state.get_or_404())


@pytest.mark.slow
@pytest.mark.parametrize(
    "angle,depth,arm,length",
    [(5, 4, 352, 689), (170, 2, 192, 369), (35, 1, 64, 81), (145, 1, 64, 81)],
)
def test_recover_and_replay(square, angle, depth, arm, length, monkeypatch):
    """Exercise both an unclosed pair and an overlong through staple."""
    from backend.core import phase_join_fit, phase_join_ik
    from backend.core.phase_join import construct, placements
    from backend.core.phase_join_retry import BridgeSearchError
    from backend.api.part_phase_join import replay

    source = square(host_bp=2 * arm + 1, stem_bp=length)
    body = settings(
        source, intersection_angle_deg=angle, corner_depth=depth, attachment_bp=arm
    )
    plan = registration(source, body)
    with pytest.raises(BridgeSearchError):
        construct(source, body, "first-pass", placements(plan, arm), plan)
    report = preview(body)
    assert report["valid"], report.get("errors")

    def no_search(*args, **kwargs):
        pytest.fail("Apply and replay should use the recorded cuts and torsions")

    monkeypatch.setattr(phase_join_fit, "solve", no_search)
    monkeypatch.setattr(phase_join_ik, "solve", no_search)
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    params = saved.feature_log[-1].params
    assert params["phase_join_version"] == 8 and params["retry"]
    result, _ = replay(source, params)
    assert result.helices == saved.helices
    assert result.strands == saved.strands
    assert result.crossovers == saved.crossovers
    assert result.forced_ligations == saved.forced_ligations
    assert not (junction_errors(saved) or occupancy_errors(saved))
    if length == 81:
        verify_atoms(saved)
    with pytest.raises(ValueError, match="unsupported"):
        replay(source, params | {"retry": False})
