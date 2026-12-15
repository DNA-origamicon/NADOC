"""Thermodynamic routing, supported stretches and exact sequence-free fallback."""

from math import isfinite

import pytest

from backend.api import headless_build as editor, state
from backend.api.routes_assign_sequences import (
    full_autostaple_endpoint,
    _FullAutostapleBody,
)
from backend.core.models import LatticeType
from backend.core.scaffold_register import Conditions, score_registers
from backend.core.staple_thermodynamics import binding_cost
from backend.core.staple_length_limit import staple_lengths
from scripts.agent_structure_guard import audit
from tests.test_experimental_autostaple import topology


def test_cost_matches_register_score_at_equal_conditions():
    # The heatmap assumes 200 nM effective free staple. Use 205 - 10/2 nM
    # in the independent register kernel, including an origin-spanning duplex.
    seq = "GTTCTAACCTACGAGTCCCGATTACACCGTGATCGTACGCTG"
    domains = [[*range(len(seq) - 4, len(seq)), 0, 1, 2, 3], list(range(12, 24))]
    expected = score_registers(
        seq,
        [domains],
        Conditions(
            temperature_c=50, scaffold_nM=10, staple_nM=205, magnesium_mM=10, tris_mM=0
        ),
    )[0]
    pieces = ["".join(seq[k] for k in indices) for indices in domains]
    assert binding_cost(pieces, [18], 50) == pytest.approx(-20 * expected, abs=1e-10)
    assert binding_cost(["ATNN"], [], 50) is None
    assert isfinite(binding_cost(["G" * 300], [], 50))


def route(**kwargs):
    response = full_autostaple_endpoint(_FullAutostapleBody(**kwargs))
    return state.get_or_404(), response["full_autostaple"]


@pytest.mark.parametrize("unknown", [0, 40, 168])
def test_assigned_scaffold_scoring_and_partial_fallback(unknown):
    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle(
            [(0, 0)], 168, lattice=LatticeType.SQUARE, ligate_adjacent=False
        )
        seq = ("ATTATC" * 28)[: 168 - unknown] + "N" * unknown
        standard, stats = route(custom_sequence=seq)
        assert "thermodynamics" not in stats["nick_report"]
        assert min(staple_lengths(standard)[0].values()) >= 21
        after, stats = route(
            scaffold_name="assigned",
            experimental={"preserve_overhang_nicks": False},
            max_staple_length=60,
        )
        report = stats["experimental"]["nick_report"]["thermodynamics"]
        assert after.scaffolds()[0].sequence == seq
        assert report["final_cost"] <= report["initial_cost"] + 1e-10
        assert (
            21
            <= min(staple_lengths(after)[0].values())
            <= max(staple_lengths(after)[0].values())
            <= 60
        )
        assert bool(report["scored_staples"]) == (unknown < 168)
        assert bool(report["fallback_staples"]) == (unknown > 0)
        if unknown == 168:
            assert topology(standard) == topology(after)
            assert report["paired_nt"] == 0
        elif unknown == 0:
            assert report["paired_nt"] == 168
            assert report["improved_runs"] > 0
            assert topology(standard) != topology(after)
        else:
            partial = [
                s.domains
                for s in standard.strands
                if not s.is_scaffold and "N" in s.sequence
            ]
            assert partial
            assert all(d in [s.domains for s in after.strands] for d in partial)
        assert audit(after)["status"] == "verified"


@pytest.mark.parametrize(
    "lattice,radius", [(LatticeType.SQUARE, 4), (LatticeType.HONEYCOMB, 3)]
)
@pytest.mark.parametrize("col", [0, 1])
def test_exterior_pairs_on_both_staple_directions_and_legacy_replay(
    lattice, radius, col
):
    from backend.api.part_auto_commands import build
    from backend.core.crossover_positions import crossover_neighbor
    from backend.core.lattice import overhang_candidate_error

    def nicks(design):
        spans = sorted(
            tuple(sorted((d.start_bp, d.end_bp)))
            for s in design.strands
            if not s.is_scaffold
            for d in s.domains
        )
        assert all(a[1] + 1 == b[0] for a, b in zip(spans, spans[1:]))
        return [end for _, end in spans[:-1]]

    with editor.scratch_session(lattice):
        source = editor.create_bundle(
            [(0, col)], 163, lattice=lattice, ligate_adjacent=False
        )
        off, stats = route(
            custom_sequence="N" * 163,
            max_staple_length=60,
            experimental={"preserve_overhang_nicks": False},
        )
        assert "overhang_alignment" not in stats["experimental"]["nick_report"]
        feature = off.feature_log[-1]
        legacy = dict(
            feature.params,
            experimental_nicks=3,
            experimental=dict(feature.params["experimental"]),
        )
        del legacy["experimental"]["preserve_overhang_nicks"]
        assert topology(build(feature.op_kind, source, legacy)) == topology(off)

        on, stats = route(
            scaffold_name="assigned", experimental={}, max_staple_length=60
        )
        assert (
            on.feature_log[-1].params["experimental"]["preserve_overhang_nicks"] is True
        )
        report = stats["experimental"]["nick_report"]
        assert report["thermodynamics"]["paired_nt"] == 0
        before, after = nicks(off), nicks(on)
        assert len(before) == len(after)
        moved = [(a, b) for a, b in zip(before, after) if a != b]
        assert len(moved) == report["overhang_alignment"]["moved_nicks"] > 0
        h = on.helices[0]
        direction = next(
            s.domains[0].direction for s in on.strands if not s.is_scaffold
        )
        for a, b in moved:
            assert abs(a - b) <= radius
            cell = crossover_neighbor(lattice, *h.grid_pos, b)
            assert cell is not None
            for end in (b, b + 1):
                assert overhang_candidate_error(on, h, end, direction, *cell) is None
        assert not on.overhangs
        assert all(21 <= n <= 56 for n in staple_lengths(on)[0].values())
        assert audit(on)["status"] == "verified"


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
def test_overhang_alignment_excludes_enclosed_and_occupied_cells(lattice):
    from backend.core.models import Direction
    from backend.core.overhang_nicks import OverhangNicks

    # On either lattice, the odd cell at (0, 1) addresses the hole at (0, 0).
    cells = [(r, c) for r in (-1, 0, 1) for c in (-1, 0, 1) if (r, c) != (0, 0)]
    with editor.scratch_session(lattice):
        design = editor.create_bundle(cells, 64, lattice=lattice, ligate_adjacent=False)
        helix = next(h for h in design.helices if h.grid_pos == (0, 1))
        alignment = OverhangNicks(design)
        inside, outside = (31, 15) if lattice == LatticeType.SQUARE else (6, 20)
        assert not alignment.compatible((helix.id, inside, Direction.FORWARD))
        assert alignment.compatible((helix.id, outside, Direction.FORWARD))
        assert not alignment.exterior.exposed((0, 1), helix.axis_start.z)


def test_alignment_respects_hard_cap_and_reports_post_move_binding_cost():
    from backend.core.thermodynamic_nicks import NickScoring

    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle(
            [(0, 0)], 164, lattice=LatticeType.SQUARE, ligate_adjacent=False
        )
        fixed, stats = route(
            custom_sequence=("ATTCGC" * 28)[:164],
            max_staple_length=41,
            experimental={"min_length": 41, "max_merged_length": 41},
        )
        # All four staples would have to stay at exactly 41 nt.
        assert list(staple_lengths(fixed)[0].values()) == [41] * 4
        assert (
            stats["experimental"]["nick_report"]["overhang_alignment"]["moved_nicks"]
            == 0
        )
        on, stats = route(
            scaffold_name="assigned", experimental={}, max_staple_length=60
        )
        report = stats["experimental"]["nick_report"]
        alignment = report["overhang_alignment"]
        assert alignment["moved_nicks"] > 0
        scoring = NickScoring(on)
        lengths = staple_lengths(on)[0]
        final = sum(
            scoring.path_cost(s)(0, lengths[s.id])
            for s in on.strands
            if not s.is_scaffold
        )
        assert final == pytest.approx(
            report["thermodynamics"]["final_cost"] + alignment["cost_change"]
        )
        assert audit(on)["status"] == "verified"
