"""Full preview, command replay, attachment, and geometric bounds on continuous turns."""

import pytest
from fastapi import HTTPException
import numpy as np

from backend.api import headless_build as editor, state
from backend.api.routes_corner import PreviewMiter, preview_phase_miter
from backend.core.atomistic import build_atomistic_model
from backend.core.atomistic_clash_display import atomistic_clash_report
from backend.core.ring_piercing import model_piercings
from backend.core.models import LatticeType
from backend.core.phase_miter_ports import port_bounds
from tests.test_honeycomb_phase_miter import preview_and_commit, reopened
from tests.test_phase_miter import assert_miter_connections, source


@pytest.mark.parametrize("lattice", list((LatticeType.SQUARE, LatticeType.HONEYCOMB)))
def test_continuous_preview_apply_edit_and_replay(lattice, tmp_path):
    with editor.scratch_session(lattice):
        editor.create_bundle(
            [(-2, 3), (-1, 4), (0, 4)], 253, lattice=lattice, ligate_adjacent=False
        )
        first = preview_and_commit(87.625, 126)
        row = first.feature_log[-1]
        assert row.params["_proof_version"] == 4
        assert len(row.params["transfers"]) == 3
        assert all(h.phase_miter.transfer is not None for h in first.helices)
        assert_miter_connections(first, build_atomistic_model(first))
        saved = reopened(first, tmp_path / "__e2e__continuous.nadoc")
        assert saved.feature_log[-1].params == row.params
        grid = preview_and_commit(90, 126, row.id)
        assert grid.feature_log[-1].params["_proof_version"] == 3
        assert all(h.phase_miter.transfer is None for h in grid.helices)
        again = preview_and_commit(155.5, 127, row.id)
        saved = reopened(again, tmp_path / "__e2e__above150.nadoc")
        assert saved.feature_log[-1].id == row.id
        assert saved.feature_log[-1].params["angle_deg"] == 155.5
        assert [h.id for h in saved.helices] == [h.id for h in first.helices]
        assert all(
            h.bp_start
            <= port_bounds(h)[0]
            <= port_bounds(h)[1]
            < h.bp_start + h.length_bp
            for h in saved.helices
        )
        model = build_atomistic_model(saved)
        assert_miter_connections(saved, model)
        assert not model_piercings(model)
        assert not atomistic_clash_report(model)["count"]


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
def test_short_arm_rejects_without_mutation(lattice):
    with editor.scratch_session(lattice):
        editor.create_bundle(
            [(0, 0), (7, 0)], 129, lattice=lattice, ligate_adjacent=False
        )
        before = state.copy_for_persist()
        with pytest.raises(HTTPException, match="arm"):
            preview_phase_miter(
                PreviewMiter(
                    **source(), position_bp=34, angle_deg=151.2, direction_deg=0
                )
            )
        assert before == state.copy_for_persist()


def test_continuous_honeycomb_fallback_and_native_screen():
    with editor.scratch_session(LatticeType.HONEYCOMB):
        editor.create_bundle(
            list(np.ndindex(8, 8)),
            673,
            lattice=LatticeType.HONEYCOMB,
            ligate_adjacent=False,
        )
        doc = preview_and_commit(145.25, 326)
        fit = doc.feature_log[-1].params["transfers"]["7"]
        assert [
            fit["fixed"],
            fit["moving"],
            len(fit["scaffold"]),
            len(fit["staple"]),
        ] == [119, 116, 3, 5]
        model = build_atomistic_model(doc)
        assert_miter_connections(doc, model)
        assert not model_piercings(model)
        assert not atomistic_clash_report(model)["count"]


@pytest.mark.parametrize("hc", [False, True])
@pytest.mark.parametrize("parity", [0, 1])
def test_limit_is_the_upper_envelope_of_all_donor_trims(hc, parity):
    from backend.core import phase_miter as m
    from backend.core.phase_miter_continuous import effective, station_limit

    bank = m.hc.table() if hc else m.table()
    k = np.rint(effective(hc, np.arange(5, 151, 5)[:, None], np.arange(8), parity))
    cuts = bank.cuts.reshape(30, -1, 8, 2, 4)[:, :, :, parity, :2]
    possible = (k[:, None, :, None] - cuts).reshape(-1, 2)
    # +1 for the most favorable integer phase image, then one asymmetric shift.
    slack = (possible[:, None] + 1 + np.array([[1, 0], [0, 1]])).reshape(-1, 2)
    for difference in range(-10, 11):
        arms = [100, 100 + difference]
        assert station_limit(*arms, hc, parity) == (slack + arms).min(1).max()


def test_steep_turn_contact_is_advisory():
    from backend.core.phase_miter_continuous import _engine

    # Verified local contact at the high end. Retain the chemically closed pair.
    records, advisory = _engine(True).solve(170, 0, np.full((16, 2), 1000))
    assert len(records) == 16 and advisory
