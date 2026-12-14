"""Phase-Aware Join live input, native clearance and preview ownership."""

import numpy as np
import pytest
from fastapi import HTTPException
from backend.api import headless_build as editor
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import apply, preview
from backend.core import phase_join_search
from backend.core.models import LatticeType
from backend.core.phase_join_clearance import _window
from backend.core.phase_join_fit import _drag_fit, ProvisionalCut
from backend.core.phase_join_pairs import PairedLookup
from tests.test_phase_join import settings, make_inputs


def test_drag_counts_distinct_screened_cuts_and_bounds_work():
    # The fourth distinct port pair closes the constrained lane in case 11960.
    ports = [(29, 31)] * 20 + [(29, 32), (28, 31), (29, 33)]
    attempts = []

    class Lookup:
        def solve(self, f, h, *, compact):
            assert not compact
            attempts.append((f, h))
            if (f, h) == (29, 33):
                return (f, h)

    assert _drag_fit(Lookup(), ports) == (29, 33)
    assert len(attempts) == 4
    attempts.clear()
    assert _drag_fit(Lookup(), [(1, k) for k in range(1, 20)]) == ProvisionalCut(1, 1)
    assert len(attempts) == 6


def test_bounds_use_finite_cylinders_and_both_directions():
    assert _window(3, 0, 10, 1, 0, 0, 100, 90) is None
    assert _window(0, 0, 40, 1, 0, 0, 100, 90) is None
    for sign in [-1, 1]:
        window = _window(0, -2, 25, 0.1, sign * np.sqrt(0.99), -90, 100, 160)
        a, b, c, d = window
        assert a <= round((25 + sign * 20 * np.sqrt(0.99)) / 0.334) <= b
        assert c <= 60 <= d


def test_motion_skips_inserts_and_only_settled_fit_can_apply(monkeypatch):
    calls = []
    solve = PairedLookup.solve

    def count(self, f, h, *, compact):
        calls.append(compact)
        return solve(self, f, h, compact=compact)

    monkeypatch.setattr(PairedLookup, "solve", count)
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            source = make_inputs()
            before = source.model_dump_json()
            body = settings(source, corner_depth=2, intersection_angle_deg=105.38)
            moving = body.model_copy(update={"drag_preview": True})
            assert moving.model_dump() == body.model_dump()
            with monkeypatch.context() as patch:
                patch.setattr(
                    "backend.core.phase_miter_continuous.Continuous.project",
                    lambda *_: pytest.fail("coupled fallback during motion"),
                )
                patch.setattr(
                    "backend.core.phase_join_ik.solve",
                    lambda *_: pytest.fail("residual fit during motion"),
                )
                snap = preview(moving)
            assert (
                snap["valid"] and snap["provisional"] and snap["preview_token"] is None
            )
            assert calls and not any(calls)
            assert len(snap["backbones"]) == 64 and all(
                np.isfinite(p).all() for p in snap["backbones"]
            )
            assert {role for role, *_ in snap["cylinders"]} == {0, 1, 2}
            with monkeypatch.context() as patch:
                patch.setattr(PairedLookup, "solve", lambda *_, **kw: None)
                patch.setattr(
                    "backend.core.phase_miter_continuous.Continuous.project",
                    lambda *_: pytest.fail("coupled fallback during motion"),
                )
                partial = preview(moving)
            assert partial["provisional"] and partial["preview_token"] is None
            assert partial["cylinders"] and not partial["backbones"]
            full = preview(body)
            assert full["valid"] and full["preview_token"] and full["native_preview"]
            assert any(calls)
            with pytest.raises(HTTPException) as exc:
                apply(
                    moving.model_copy(update={"preview_token": full["preview_token"]})
                )
            assert exc.value.status_code == 409 and source.model_dump_json() == before
    finally:
        _skip_geometry.reset(token)


@pytest.mark.slow
def test_interfering_honeycomb_stem_rejected_before_any_fit(monkeypatch):
    # Matrix 4619. The returning core scaffold crosses the retained host.
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.HONEYCOMB):
            cells = list(np.ndindex(8, 8))
            first = editor.create_bundle(
                cells,
                1009,
                lattice=LatticeType.HONEYCOMB,
                name="__e2e__crossbar",
                ligate_adjacent=False,
            )
            result = editor.extrude_segment(
                [(i + 14, j) for i, j in cells],
                1009,
                0,
                ligate_adjacent=False,
                separate_fresh_extrusions=False,
            )
            fixed = {h.id for h in first.helices}
            source = editor.add_cluster(
                "Stem", [h.id for h in result.helices if h.id not in fixed], log=True
            )
            body = settings(
                source,
                corner_depth=0.5,
                side_face="hc-0",
                quarter_turns=0,
                attachment_bp=486,
                intersection_angle_deg=5,
            )
            monkeypatch.setattr(
                phase_join_search,
                "placements",
                lambda *_: pytest.fail("fit before clearance"),
            )
            for dragging in (False, True):
                report = preview(body.model_copy(update={"drag_preview": dragging}))
                assert not report["valid"] and "interferes" in report["errors"][0]
                assert not report.get("preview_token")
    finally:
        _skip_geometry.reset(token)
