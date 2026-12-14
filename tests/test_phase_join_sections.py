"""Phase-Aware Join on native square sections with explicit stem rolls."""

import numpy as np
import pytest
from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import apply, preview
from backend.core.join_end_side import face_catalog
from backend.core.models import Design, LatticeType
from backend.core.phase_join import registration
from backend.core.phase_join_sections import DirectionConflict
from backend.core.topology_integrity import junction_errors, occupancy_errors
from tests.test_phase_join import make_inputs, settings, verify_atoms


@pytest.fixture
def square():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            yield make_inputs
    finally:
        _skip_geometry.reset(token)


def rect(rows, cols, *holes):
    return [p for p in np.ndindex(rows, cols) if p not in holes]


@pytest.mark.parametrize("end", ["start", "end"])
def test_roll_screening(square, end, monkeypatch):
    from backend.api import part_phase_join

    source = square(rect(4, 4), rect(4, 4))

    def no_fit(*args):
        pytest.fail("Must reject same-end contact before fitting.")

    monkeypatch.setattr(part_phase_join, "search", no_fit)
    for face in ("row+", "row-", "column+", "column-"):
        rolls = []
        for k in range(4):
            body = settings(
                source, end_face=end, corner_depth=2, side_face=face, quarter_turns=k
            )
            try:
                plan = registration(source, body)
            except DirectionConflict:
                result = preview(body)
                assert not result["valid"] and "preview_token" not in result
                error = result["compatibility"]
                assert error["kind"] == "direction" and error["roll_deg"] == 90 * k
                assert len(error["pairs"]) == 16 and "5′–5′" in error["reason"]
            else:
                assert plan.roll == 90 * k and len(plan.pairs) == 16
                rolls.append(k)
        assert rolls in [[0, 2], [1, 3]]


@pytest.mark.parametrize(
    "host,stem,depth,roll",
    [
        (rect(4, 4), rect(4, 4), 2, 2),
        (rect(5, 4), rect(4, 6), 3, 1),
        (rect(5, 7), rect(6, 3), 2, None),
        (rect(4, 4, (0, 1), (3, 2)), rect(4, 4, (0, 1), (3, 1)), 2, None),
        (rect(2, 1), rect(2, 1), 1, None),
        (rect(6, 10), rect(10, 10), 5, None),
        (rect(8, 16), rect(16, 16), 8, None),
    ],
)
def test_registered_footprint(square, host, stem, depth, roll):
    from scripts.agent_structure_guard_worker import bounded_audit

    source = square(host, stem)
    assert all(c["eligible"] for c in face_catalog(source)["clusters"])
    body = settings(source, corner_depth=depth, quarter_turns=roll)
    report = preview(body)
    assert report["valid"], report.get("errors")
    assert len(report["cuts"]) + report["residual_staples"] == len(stem)
    if roll is not None:
        assert report["roll_deg"] == 90 * roll
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert not (junction_errors(saved) or occupancy_errors(saved))
    params = saved.feature_log[-1].params
    assert params["quarter_turns"] == roll and params["roll_deg"] == report["roll_deg"]
    assert bounded_audit(saved, document=True)["status"] == "verified"
    from backend.api.part_phase_join import replay

    assert params["lateral_shift"] == report["lateral_shift"]
    with pytest.raises(ValueError, match="registration"):
        replay(source, params | {"lateral_shift": report["lateral_shift"] + 1})


@pytest.mark.slow
@pytest.mark.parametrize(
    "host,stem,depth",
    [
        (rect(5, 4), rect(4, 6), 3),
        (rect(5, 7), rect(6, 3), 2),
        (rect(4, 4, (0, 1), (3, 2)), rect(4, 4, (0, 1), (3, 1)), 2),
    ],
)
def test_native_contacts(square, host, stem, depth):
    source = square(host, stem)
    body = settings(source, corner_depth=depth)
    report = preview(body)
    assert report["valid"], report.get("errors")
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    print(verify_atoms(saved))


def test_odd_span_conflict_is_not_silently_rotated(square):
    source = square(rect(5, 5), rect(5, 4))
    report = preview(settings(source, corner_depth=2, quarter_turns=0))
    assert report["compatibility"]["kind"] == "direction"
    assert report["compatibility"]["roll_deg"] == 0
    assert "preview_token" not in report
    plan = registration(source, settings(source, corner_depth=2))
    assert plan.roll in (90, 270)


def test_unmatched_flank_is_alignment_error(square):
    source = square(rect(5, 4), rect(4, 4, (0, 2)))
    report = preview(settings(source, corner_depth=2, quarter_turns=0))
    assert not report["valid"] and report["compatibility"] is None
    assert "matching ports" in report["errors"][0]
    assert "preview_token" not in report


def test_manual_roll_bound_to_preview_token(square):
    from fastapi import HTTPException

    source = square(rect(4, 4), rect(4, 4))
    body = settings(source, corner_depth=2, quarter_turns=0)
    report = preview(body)
    assert report["valid"]
    with pytest.raises(HTTPException) as err:
        apply(
            body.model_copy(
                update=dict(quarter_turns=2, preview_token=report["preview_token"])
            )
        )
    assert err.value.status_code == 409
