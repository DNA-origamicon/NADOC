"""Production azimuth tests for native Full, Apply and proof replay."""

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import headless_build as editor, state
from backend.api.routes_corner import PreviewMiter, preview_phase_miter
from backend.core.models import LatticeType
from backend.core.atomistic import build_atomistic_model
from backend.core.ring_piercing import model_piercings
from backend.core.atomistic_clash_display import atomistic_clash_report
from tests.test_phase_miter import source, assert_miter_connections
from tests.test_honeycomb_phase_miter import preview_and_commit, reopened


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
def test_directed_replay_and_edit(lattice, tmp_path):
    with editor.scratch_session(lattice):
        editor.create_bundle(
            [(-2, 3), (-1, 4), (0, 4), (-1, 12)],
            253,
            lattice=lattice,
            ligate_adjacent=False,
        )
        first = preview_and_commit(90, 126, direction=35)
        row = first.feature_log[-1]
        assert row.params["_proof_version"] == 5 and row.params["direction_deg"] == 35
        assert len(row.params["transfers"]) == 4
        saved = reopened(first, tmp_path / "__e2e__direction.nadoc")
        assert saved.feature_log[-1].params == row.params
        assert_miter_connections(saved, build_atomistic_model(saved))
        edited = preview_and_commit(87.625, 127, row.id, direction=225)
        assert edited.feature_log[-1].params["direction_deg"] == 225
        assert edited.feature_log[-1].id == row.id
        assert_miter_connections(edited, build_atomistic_model(edited))
        fractional = preview_and_commit(87.625, 127, row.id, direction=21.718294)
        params = fractional.feature_log[-1].params
        assert params["direction_deg"] == 21.718294
        assert all(v["direction_deg"] == 21.718294 for v in params["transfers"].values())
        saved = reopened(fractional, tmp_path / "__e2e__azimuth.nadoc")
        assert saved.feature_log[-1].params == params
        assert_miter_connections(saved, build_atomistic_model(saved))
        for turn, version in [(87.625, 4), (90, 3)]:
            aligned = preview_and_commit(turn, 126, row.id)
            assert aligned.feature_log[-1].params["_proof_version"] == version
        final = preview_and_commit(90, 126, row.id, direction=355)
        assert final.feature_log[-1].params["_proof_version"] == 5


def test_diagonal_shortens_available_turn():
    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle(
            [(0, 0), (7, 0), (0, 7), (7, 7)],
            673,
            lattice=LatticeType.SQUARE,
            ligate_adjacent=False,
        )
        before = state.copy_for_persist()
        with pytest.raises(HTTPException, match="beyond an arm"):
            preview_phase_miter(
                PreviewMiter(
                    **source(), angle_deg=160, position_bp=336, direction_deg=45
                )
            )
        assert state.copy_for_persist() == before


@pytest.mark.parametrize(
    "lattice,bp", [(LatticeType.SQUARE, 267), (LatticeType.HONEYCOMB, 326)]
)
def test_pilot_8x8_contacts(lattice, bp):
    with editor.scratch_session(lattice):
        editor.create_bundle(
            list(np.ndindex(8, 8)), 673, lattice=lattice, ligate_adjacent=False
        )
        doc = preview_and_commit(90, bp, direction=35)
        model = build_atomistic_model(doc)
        assert_miter_connections(doc, model)
        assert not model_piercings(model)
        assert not atomistic_clash_report(model)["count"]


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
def test_fractional_direction_full_bundle(lattice):
    with editor.scratch_session(lattice):
        editor.create_bundle(
            list(np.ndindex(8, 8)), 673, lattice=lattice, ligate_adjacent=False
        )
        doc = preview_and_commit(87.25, 336, direction=32.5)
        model = build_atomistic_model(doc)
        assert_miter_connections(doc, model)
        assert not model_piercings(model)
        assert not atomistic_clash_report(model)["count"]
