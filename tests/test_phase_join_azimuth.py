"""Phase-Aware Join at a signed azimuth from the selected crossbar face."""

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import state
from backend.api.doc_context import _skip_geometry
from backend.api.part_phase_join import replay
from backend.api.routes_cluster_join import apply, preview
from backend.core.models import Design
from backend.core.phase_join import registration
from backend.core.phase_join_azimuth import ports
from backend.core.phase_miter import RISE
from backend.core.topology_integrity import junction_errors, occupancy_errors
from scripts.agent_structure_guard_worker import bounded_audit
from tests.test_phase_join import settings, verify_atoms
from tests.test_phase_join_angle import square as square
from tests.test_phase_join_honeycomb import honeycomb as honeycomb


@pytest.mark.parametrize("azimuth", [-37.25, 19.875, 45])
@pytest.mark.parametrize("end", ["start", "end"])
def test_azimuth_keeps_face_pivot_and_beam_angle(square, end, azimuth):
    cells = list(np.ndindex(4, 4))
    source = square(cells, cells)
    body = settings(source, corner_depth=2, intersection_angle_deg=74.625, end_face=end)
    old = registration(source, body)
    plan = registration(source, body.model_copy(update=dict(azimuth_deg=azimuth)))
    a, t = np.deg2rad([azimuth, body.intersection_angle_deg])
    expected = [-np.sin(a) * np.sin(t), np.cos(a) * np.sin(t), np.cos(t)]
    np.testing.assert_allclose(
        plan.rotation[:, 2] * plan.stem_sign, expected, atol=1e-12
    )
    assert plan.pairs == old.pairs
    # Independent least-squares intersection of the actual skew centerlines.
    z = np.array([0, 0, 1])
    directions = np.column_stack((z, -np.array(expected)))
    for (h, s, side, _, _), _, port in ports(plan, body.attachment_bp):
        delta = (
            plan.hinge
            + plan.rotation @ ([s.axis_start.x, s.axis_start.y, 0] - plan.center)
            - [h.axis_start.x, h.axis_start.y, body.attachment_bp * RISE]
        )
        stations = np.linalg.lstsq(directions, delta, rcond=None)[0]
        flank = port.flank
        travel = port.height * np.tan(np.deg2rad(flank.angle / 2))
        np.testing.assert_allclose(
            stations,
            [
                -side * (flank.host * RISE + flank.host_residual + travel),
                flank.stem * RISE - flank.stem_residual + travel,
            ],
            atol=1e-12,
        )
        np.testing.assert_allclose(
            delta - directions @ stations, side * port.gap * plan.lateral, atol=1e-12
        )
    for p in [plan, old]:
        pivot = p.hinge + p.beam.inset / p.beam.sine * p.stem_sign * p.rotation[:, 2]
        np.testing.assert_allclose(pivot, [3.375, 7.875, 64 * 0.334], atol=1e-12)


def test_default_and_invalid_azimuth(square):
    source = square()
    body = settings(source)
    assert "azimuth_deg" not in body.model_dump()
    assert settings(source, azimuth_deg=0).model_dump() == body.model_dump()
    for value in [float("nan"), float("inf"), True, "10", -181, 181]:
        with pytest.raises(ValueError):
            settings(source, azimuth_deg=value)


@pytest.mark.parametrize(
    "azimuth,angle,reason",
    [
        (-180, 5, "No closed bridge"),
        (180, 175, "No closed bridge"),
        (-45, 5, "Insufficient arm length"),
    ],
)
def test_boundary_angles_reach_solver_without_authorizing_invalid_apply(
    square, azimuth, angle, reason
):
    cells = list(np.ndindex(4, 4))
    source = square(cells, cells, host_bp=321, stem_bp=321)
    body = settings(
        source,
        corner_depth=2,
        attachment_bp=160,
        intersection_angle_deg=angle,
        azimuth_deg=azimuth,
    )
    before = source.model_dump_json()
    report = preview(body)
    assert not report["valid"] and not report.get("preview_token")
    assert reason in report["errors"][0]
    with pytest.raises(HTTPException) as exc:
        apply(body)
    assert exc.value.status_code == 409
    assert state.revision() == body.expected_revision
    assert state.get_or_404().model_dump_json() == before


@pytest.mark.parametrize(
    "lattice,face,end,angle,azimuth,depth,width",
    [
        ("square", "row+", "start", 90, 15.25, 2, 4),
        ("square", "row+", "start", 90, 45, 1, 2),
        ("square", "column-", "end", 105.38, -7.125, 1, 4),
        ("honeycomb", "hc-6", "end", 74.625, -10.5, 2, 4),
    ],
)
def test_azimuth_preview_apply_replay(
    request, lattice, face, end, angle, azimuth, depth, width
):
    source = request.getfixturevalue(lattice)
    if lattice == "square":
        cells = list(np.ndindex(width, width))
        source = source(cells, cells)
    body = settings(
        source,
        side_face=face,
        end_face=end,
        corner_depth=depth,
        intersection_angle_deg=angle,
        azimuth_deg=azimuth,
    )
    drag = preview(body.model_copy(update={"drag_preview": True}))
    assert drag["valid"] and drag["cylinders"] and not drag["preview_token"], drag.get(
        "errors"
    )
    report = preview(body)
    assert report["valid"], report.get("errors")
    assert report["azimuth_deg"] == azimuth
    checked = body.model_copy(update={"preview_token": report["preview_token"]})
    with pytest.raises(HTTPException) as exc:
        apply(checked.model_copy(update={"azimuth_deg": azimuth + 1}))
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
    feature = saved.feature_log[-1]
    assert feature.params["azimuth_deg"] == azimuth
    assert feature.params["phase_join_version"] >= 13
    assert "Azimuth" in feature.label
    assert len(feature.params["transfers"]) == len(report["cuts"])
    assert not (junction_errors(saved) or occupancy_errors(saved))
    assert bounded_audit(saved, document=True)["status"] == "verified"
    with pytest.raises(ValueError):
        replay(source, feature.params | {"azimuth_deg": azimuth + 1})
    with pytest.raises(ValueError, match="unsupported"):
        replay(
            source,
            feature.params
            | {"phase_join_version": feature.params["phase_join_version"] - 8},
        )
    verify_atoms(saved)
