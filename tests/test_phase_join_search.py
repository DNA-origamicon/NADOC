"""Atom-level checks for the oblique square Join retry."""

from types import SimpleNamespace

import numpy as np
import pytest

from backend.core import phase_miter as m, phase_miter_fit as f
from backend.core.phase_join_contacts import InsertScreen, improve


def test_insert_screen_matches_full_graph():
    # Include a distant fixed bond crossing a mobile ring. The two bases
    # are outside the cutoff even though their O3'-P midpoint is inside.
    base = m.table().master[0, 0, 0, 0]
    fixed = np.stack([base + [x, 0, 0] for x in (-10.0, 20.0, 10.0, 0.0, 3.0)])
    mobile = np.array([base.copy(), base + [0.6, 0, 0]])
    ring = mobile[0, f.library()[2][0][0][1]]
    center = ring.mean(0)
    normal = m._unit(np.cross(ring[1] - ring[0], ring[2] - ring[0]))
    fixed[0] += center - 10 * normal - fixed[0, 8]
    fixed[2] += center + 10 * normal - fixed[2, 0]
    graph = SimpleNamespace(
        owner=np.array([-1] * 5 + [0, 0]),
        mov=np.arange(7) >= 5,
        edges=np.array([[0, 2], [3, 5], [5, 6], [6, 4]]),
        last=np.array([], int),
        hi=np.array([], int),
    )
    screen = InsertScreen(graph, fixed)
    for delta in [0, 1.0, 12.0]:
        y = mobile + [delta, 0, 0]
        expected = f.local_events(graph, np.concatenate((fixed, y)), np.zeros(7, int))
        if not delta:
            assert expected[0] and any(b == [8, 2 * f.M] for b, _ in expected[1])
        assert screen.events(y) == expected


@pytest.mark.parametrize("improved", [True, False])
def test_rank_requires_closure_and_no_new_contact(improved):
    # First alternative misses closure. Next trades two clashes for a new
    # piercing. A strict subset can be accepted without clearing both.
    old = [[[0, 1], [0, 2]], []]
    screen = SimpleNamespace(graph=SimpleNamespace(owner=np.array([0])))

    def events(z):
        if z.item() == 194 and improved:
            return [[[0, 1]], []]
        return [[], [[[0, 1], [3, 4, 5, 6, 7]]]]

    screen.events = events

    def trial(i, seed):
        return (1 if seed == 192 else 0), np.array([seed]), np.array([seed])

    steps = [np.array([0])]
    coords = np.zeros((1, 1))
    improve(screen, coords, np.ones_like(coords, bool), steps, old, trial)
    assert coords.item() == steps[0].item() == (194 if improved else 0)


@pytest.mark.parametrize("angle,clear", [(164.99, False), (165, False), (175, True)])
def test_shifted_search_only_on_failed_extreme_turns(monkeypatch, angle, clear):
    from backend.core import phase_join_fit as fit
    from backend.core.phase_join_angle import Beam

    flank = Beam.at(angle, 8, 1).flank(1)
    queried = []
    engine = fit.engine()
    real = fit._phase_candidates

    def candidates(e, angle, p, left, right, r, k):
        queried.append((p, r.copy(), k.copy()))
        return real(e, angle, p, left, right, r, k)

    def project(angle, off, order, cuts, avail, heights, registered):
        trace = np.zeros(order.shape, int)
        picks = np.zeros(len(order), int)
        q = np.zeros((len(order), 2, 7, 6))
        if len(order) == 2:
            picks[0] = -1
            trace[1, 0] = 4
        else:
            k = round(np.tan(np.deg2rad(angle / 2)) / m.RISE)
            assert len(order) == 1 and 1 <= order.shape[1] <= 400
            assert cuts[:, :, :2].min() >= k - 6 and cuts[:, :, :2].max() <= k + 17
            assert len(np.unique(np.column_stack((order[0], cuts[0])), axis=0)) == len(
                order[0]
            )
            trace[0, 0] = 4 if clear else 3
        return trace, picks, q

    broad = []

    def fallback(e, angle, p, h, reg, limits, blocked=()):
        assert not blocked
        broad.append(p)
        return 0, [5, 6, 3, 4], np.zeros((2, 7, 6)), True

    monkeypatch.setattr(fit, "_phase_candidates", candidates)
    monkeypatch.setattr(engine, "project", project)
    monkeypatch.setattr(fit, "retry_lane", fallback)
    result = fit.solve(
        1, 192, 64, 1, np.eye(3), np.eye(3), [700, 700, 50], 1, flank=flank, retry=True
    )
    assert broad == ([] if clear else [0])
    assert len(queried) == (3 if angle >= 165 else 2)
    if angle >= 165:
        p, r, k = queried[-1]
        assert p == 0
        np.testing.assert_array_equal(r, np.repeat(queried[0][1], 2))
        np.testing.assert_array_equal(k, queried[0][2] - [6, 4])
    assert len(result) == 2
