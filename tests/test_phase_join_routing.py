"""Square residual cut and turn algebra, independently of molecular placement."""

from types import SimpleNamespace
import pytest
from backend.core.models import Direction, LatticeType
from backend.core.crossover_positions import crossover_neighbor
from backend.core.phase_join_routing import stem_turns, staple_windows


def track(i, w):
    return SimpleNamespace(
        id=f"track-{i}-{w}",
        grid_pos=(i, w),
        length_bp=81,
        lattice_frame_id=None,
        direction=Direction.REVERSE if (i + w) % 2 else Direction.FORWARD,
    )


@pytest.mark.parametrize("depth", [1, 2, 3])
@pytest.mark.parametrize("sign", [1, -1])
def test_balanced_stem_and_host_ports(depth, sign):
    core = {(i, w): track(i, w) for i in range(depth, 8 - depth) for w in range(8)}
    tracks = {h.id: h for h in core.values()}
    turns = stem_turns(core, sign, 8 if sign == 1 else 72)
    assert len(turns) == 8 * (4 - depth)
    assert {k for t in turns for k in (t.source, t.target)} == tracks.keys()
    for turn in turns:
        a, b = tracks[turn.source], tracks[turn.target]
        assert (a.direction == Direction.FORWARD) == (sign < 0)
        assert (
            crossover_neighbor(LatticeType.SQUARE, *a.grid_pos, turn.bp, is_scaffold=True) == b.grid_pos
        )
    through = {w: track(20 + depth + (sign < 0), w) for w in range(8)}
    windows = staple_windows(through, core, depth, 64)
    assert len(windows) == len(turns)
    for win in windows:
        cut = round(win.center - 0.5)
        first, last = win.ports(cut)
        assert (first[2], last[2]) == (False, True)
        assert last[1] - first[1] == (1 if win.forward else -1)
        assert (tracks[first[0]].direction == Direction.FORWARD) == (sign < 0)
        assert (tracks[last[0]].direction == Direction.FORWARD) == (sign > 0)


def test_catalog_return_bounds_match_exhaustive_lattice_search():
    from backend.core.phase_join_routing import last_return_sites, legal_turns

    for length in (33, 81, 369):
        grid = [track(i, w) for i in range(4) for w in range(3) if (i, w) != (2, 1)]
        for h in grid:
            h.length_bp = length
        actual = last_return_sites(grid)
        for end, sign in (("start", 1), ("end", -1)):
            first = 0 if sign == 1 else length - 1
            expected = {h.id: {} for h in grid}
            for a in grid:
                for b in grid:
                    sites = [
                        abs(bp - first)
                        for offset in range(0, length, 32)
                        for bp in legal_turns(a, b, sign, first + sign * offset)
                    ]
                    if sites:
                        expected[a.id][b.id] = expected[b.id][a.id] = max(sites)
            assert {h.id: actual[h.id][end] for h in grid} == expected


def test_slider_trim_envelope_covers_all_donor_cuts():
    import numpy as np
    from backend.core.phase_miter_continuous import Index

    library = Index(False)
    bounds = []
    for p, (_, reference) in enumerate(library.trees):
        cuts = library.bank.cuts.reshape(-1, 4)[p::2, :2]
        bounds.append((cuts - reference[:, None]).min(axis=0))
    # Both parities must fit, including the 2 bp search and 1 bp wrap.
    assert (np.max(bounds, axis=0) - 3).tolist() == [-6, -6]
