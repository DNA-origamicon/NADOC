"""Honeycomb Phase-Aware Join through the native editing and replay paths."""

import numpy as np
import pytest

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import preview, apply
from backend.api.part_phase_join import replay
from backend.core.models import Design, LatticeType
from backend.core.phase_join import registration
from backend.core.phase_join_phosphate import receivers, turned
from backend.core.phase_miter_honeycomb import table
from backend.core.phase_miter_fit import virtual
from backend.core.phase_miter import RISE
from scripts.agent_structure_guard import audit
from tests.test_phase_join import settings, verify_atoms, inspect_residual


@pytest.fixture
def honeycomb(request):
    length = getattr(request, "param", 129)
    tok = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.HONEYCOMB):
            points = list(np.ndindex(4, 4))
            host = editor.create_bundle(
                points,
                length,
                lattice=LatticeType.HONEYCOMB,
                name="__e2e__crossbar",
                ligate_adjacent=False,
            )
            result = editor.extrude_segment(
                [(i + 10, j) for i, j in points],
                length,
                0,
                ligate_adjacent=False,
                separate_fresh_extrusions=False,
            )
            used = {h.id for h in host.helices}
            yield editor.add_cluster(
                "Stem", [h.id for h in result.helices if h.id not in used], log=True
            )
    finally:
        _skip_geometry.reset(tok)


def test_plane_pairs_and_polarity(honeycomb):
    for face in ("hc-0", "hc-6"):
        for end in ("start", "end"):
            for count in range(1, 5):
                body = settings(
                    honeycomb,
                    side_face=face,
                    end_face=end,
                    corner_depth=count / 2,
                    intersection_angle_deg=83.375,
                )
                plan = registration(honeycomb, body)
                assert len(plan.pairs) == 4 * count
                assert len(plan.core) + len(plan.pairs) == 16
                assert len({s.id for h, s, *_ in plan.pairs}) == len(plan.pairs)
                assert plan.roll in (0, 180)
                for h, s, side, *_ in plan.pairs:
                    assert (h.direction == s.direction) == (side == plan.stem_sign)
                for turns in (1, 3):
                    with pytest.raises(ValueError):
                        registration(
                            honeycomb, body.model_copy(update=dict(quarter_turns=turns))
                        )
                wrong = body.model_copy(update=dict(quarter_turns=2 - plan.roll // 90))
                with pytest.raises(ValueError):
                    registration(honeycomb, wrong)
    with pytest.raises(ValueError):
        settings(honeycomb, side_face="hc-0", corner_depth=1.25)


def test_returning_phosphate_across_repeat():
    bank = table().master
    for phase in range(21):
        for rev in [0, 1]:
            prev = phase + (1 if rev else -1)
            site = bank[1 - rev, rev, phase, 0]
            other = bank[1 - rev, rev, prev % 21, 0] + [0, 0, (prev - phase) * RISE]
            result = turned(site, other)
            np.testing.assert_array_equal(
                result[[0, *range(3, len(site))]], site[[0, *range(3, len(site))]]
            )

            def distances(q):
                return np.linalg.norm(q[:4, None] - q[None, :4], axis=-1)

            np.testing.assert_allclose(
                distances(result), distances(site), rtol=0, atol=1e-12
            )
            a, b = np.linalg.norm(virtual(np.stack([site, result])) - other[8], axis=1)
            assert a < 0.037 < b


@pytest.mark.parametrize(
    "depth,angle,end", [(1.5, 105.38, "start"), (2, 74.625, "end")]
)
def test_apply_replay(honeycomb, depth, angle, end):
    before = honeycomb.model_dump_json()
    body = settings(
        honeycomb,
        side_face="hc-6",
        corner_depth=depth,
        end_face=end,
        intersection_angle_deg=angle,
    )
    info = preview(body)
    assert info["valid"], info["errors"]
    assert state.get_or_404().model_dump_json() == before
    assert info["native_preview"]["nucleotides_compact"]
    assert info["residual_staples"] == 16 - 8 * depth
    tok = _skip_geometry.set(False)
    try:
        response = apply(
            body.model_copy(update={"preview_token": info["preview_token"]})
        )
    finally:
        _skip_geometry.reset(tok)
    assert (
        response["nucleotides_compact"] == info["native_preview"]["nucleotides_compact"]
    )
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    params = saved.feature_log[-1].params
    assert params["method"] == "phase_join" and params["corner_depth"] == depth
    assert [h.id for h in saved.helices] == [h.id for h in honeycomb.helices]
    assert sum(bool(h.phase_miter_right) for h in saved.helices) == 4 * depth
    assert {h.phase_miter.version for h in saved.helices if h.phase_miter} == {3}
    assert (
        len(receivers(saved.forced_ligations)) == len(saved.crossovers) == 8 - 4 * depth
    )
    if saved.forced_ligations:
        from backend.core.phase_join_insert import rebuild

        returning = [k for k in saved.forced_ligations if k.phase_join_cut]
        assert len(returning) == len(saved.crossovers)
        _, whole = rebuild(saved, saved.forced_ligations, verify=True)
        _, isolated = rebuild(saved, returning, verify=True)
        for link in returning:
            np.testing.assert_array_equal(whole[link.id], isolated[link.id])
    assert (inspect_residual(saved) if saved.forced_ligations else audit(saved))[
        "status"
    ] == "verified"
    for invalid in [
        dict(stem_offset=21),
        dict(stem_offset=True),
        dict(table_sha256=""),
    ]:
        with pytest.raises(ValueError):
            replay(honeycomb, params | invalid)
    verify_atoms(saved)


@pytest.mark.slow
@pytest.mark.parametrize("honeycomb", [715], indirect=True)
def test_grazing_registration_logged_once(honeycomb, monkeypatch):
    """At the original pivot the unchanged through duplexes have four piercings."""
    from dataclasses import replace
    from backend.core import phase_join_search as solver

    body = settings(
        honeycomb,
        side_face="hc-6",
        attachment_bp=336,
        corner_depth=0.5,
        intersection_angle_deg=5,
    )
    report = preview(body)
    assert report["valid"], report.get("errors")

    def unexpected(*args, **kwargs):
        pytest.fail(
            "Apply and replay must reuse the recorded registration and torsions"
        )

    monkeypatch.setattr(solver, "_fit", unexpected)
    monkeypatch.setattr("backend.core.phase_join_ik.solve", unexpected)
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    q = saved.feature_log[-1].params
    assert q["stem_offset"] == 2 and q["attachment_bp"] == 336
    initial = registration(honeycomb, body)
    plan = replace(
        initial, pivot=initial.pivot + q["stem_offset"], retry=q.get("retry", False)
    )
    joined, report = replay(honeycomb, q)
    assert joined.helices == saved.helices
    assert joined.strands == saved.strands
    assert joined.forced_ligations == saved.forced_ligations
    assert solver._core_contacts((plan, None, joined, report)) == 0


@pytest.mark.parametrize("roll", [1, 3])
def test_same_direction_even_when_honeycomb_widths_match(roll):
    from types import SimpleNamespace
    from backend.core.phase_join_hex import options
    from backend.core.phase_join_sections import DirectionConflict
    from backend.core.models import Direction

    def port(row, col):
        return SimpleNamespace(
            id=f"{row}/{col}",
            grid_pos=(row, col),
            direction=Direction.REVERSE if (row + col) % 2 else Direction.FORWARD,
        )

    # Same lateral coordinate after an odd quarter turn. The upper and
    # lower port now both run forward, leaving one unmatched direction.
    values = list(
        options(
            [port(0, 0), port(1, 0)], [port(10, 0), port(10, 2)], "hc-6", 1, 0.5, roll
        )
    )
    assert len(values) == 1 and isinstance(values[0], DirectionConflict)
    info = values[0].compatibility
    assert info["roll_deg"] == roll * 90 and len(info["pairs"]) == 1
    assert "5′–5′" in info["reason"]


def test_phase_face_catalog_is_json_serializable(honeycomb):
    from fastapi.encoders import jsonable_encoder
    from backend.core.join_end_side import face_catalog

    entries = jsonable_encoder(face_catalog(honeycomb))["clusters"]
    assert len(entries) == 2
    assert all(c["eligible"] and c["phase_only"] is False for c in entries)
