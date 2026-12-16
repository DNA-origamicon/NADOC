"""Recovery for missing or contacting Join bridges."""

from dataclasses import replace

import numpy as np

from backend.core.constants import HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD
from backend.core.phase_join_routing import legal_turns
from backend.core.phase_miter import RISE
from backend.core.phase_miter_fit import virtual
from backend.core.scaffold_invariants import MIN_SSDNA_MARGIN


class BridgeSearchError(ValueError):
    """A second search can change the cuts without changing the attachment."""


class InsertLengthError(BridgeSearchError):
    """The residual schedule needs a shorter maximum span."""


class InsertClosureError(ValueError):
    """An initial insert failed the existing attachment tolerances."""


def _port_distances(angle, parity, height, registered, fixed, moving):
    """O3′ to virtual O3′ spans in the projection kernel's local frame."""
    theta = np.deg2rad(angle)
    cosine, sine = np.cos(theta), np.sin(theta)
    rotation = np.array([[1, 0, 0], [0, cosine, -sine], [0, sine, cosine]])
    shift = height * np.tan(theta / 2) / RISE
    for role in (0, 1):
        direction = role ^ parity
        x = registered[0, parity, direction, -fixed % registered.shape[3]].copy()
        y = registered[1, parity, direction, moving % registered.shape[3]].copy()
        x[:, :, 2] += (-fixed + shift)[:, None] * RISE
        y[:, :, 2] += (moving - shift)[:, None] * RISE
        y = y @ rotation
        donor, acceptor = (y, x) if direction else (x, y)
        yield np.linalg.norm(donor[:, 8] - virtual(acceptor), axis=1)


def retry_candidates(engine, angle, parity, height, registered, limits, blocked=()):
    """Rank feasible cuts by both strands' spans before any torsion solve."""
    k = round((height + 1) * np.tan(np.deg2rad(angle / 2)) / RISE)
    # Both slider bounds rely on this maximum 6 bp reduction. The tested
    # search window extends 17 bp in the opposite direction.
    offsets = np.arange(max(1, k - 6), k + 18)
    if min(limits[:2]) < offsets[0]:
        return None
    fixed, moving = offsets[np.indices((len(offsets),) * 2).reshape(2, -1)]
    scaffold, staple = _port_distances(angle, parity, height, registered, fixed, moving)
    bank = engine.bank.cuts.reshape(-1, 4)[parity::2]
    scores, donors, stations = [], [], []
    fits = (fixed <= limits[0]) & (moving <= limits[1])
    for f, h in blocked:
        fits &= (fixed > f) | (moving > h)
    for ns, nt in np.unique(bank[:, 2:], axis=0):
        # The span filters and ranking are heuristics. Native closure and
        # containment remain mandatory for both backbones.
        eligible = np.flatnonzero(
            fits
            & (fixed + moving >= max(ns, nt))
            & (moving + limits[2] >= max(ns, nt))
            & (scaffold <= 0.68 * ns)
            & (staple <= 0.68 * nt)
        )
        if not len(eligible):
            continue
        cost = (
            0.03 * (abs(fixed - k) + abs(moving - k))
            + 0.07 * abs(fixed - moving)
            + 0.1 * ns
            + 0.04 * nt
            + 0.85 * abs(scaffold / ns - 0.39)
            + 0.85 * abs(staple / nt - 0.39)
        )
        best = eligible[np.argsort(cost[eligible], kind="stable")[:96]]
        # Sample different depths and phases within each length pair,
        # starting with large-angle donors (descending bank indices).
        pool = np.flatnonzero((bank[:, 2] == ns) & (bank[:, 3] == nt))[::-1][:256]
        trial = np.arange(32)[:, None]
        scores.append((cost[best] + 0.052 * trial).ravel())
        donors.append((pool[(trial * 13 + best) % len(pool)] * 2 + parity).ravel())
        stations.append(np.tile(best, len(trial)))
    if not scores:
        return None
    rank = np.argsort(np.concatenate(scores), kind="stable")[:16384]
    order = np.concatenate(donors)[rank]
    at = np.concatenate(stations)[rank]
    cuts = engine.bank.cuts.reshape(-1, 4)[order]
    cuts[:, 0], cuts[:, 1] = fixed[at], moving[at]
    return order, cuts


def retry_lane(
    engine, angle, parity, height, registered, limits, blocked=(), **projection
):
    candidates = retry_candidates(
        engine, angle, parity, height, registered, limits, blocked
    )
    if candidates is None:
        return None
    order, cuts = candidates
    trace, pick, q = engine.project(
        angle,
        0,
        order[None],
        cuts[None],
        np.array([limits[:2]]),
        np.array([height]),
        registered,
        **projection,
    )
    j = pick[0]
    if j < 0:
        return None
    return order[j], cuts[j], q[0], trace[0, j] == 4


def align_returns(plan, pivot, turns, windows, caps):
    """Bring adjacent stem ends closer along the crossbar using legal repeats."""
    sign = plan.stem_sign
    axes = {h.id: h for h in plan.core.values()}
    origin = plan.center + [0, 0, pivot * RISE]

    def station(key):
        h = axes[key]
        position = np.array([h.axis_start.x, h.axis_start.y, pivot * RISE])
        dz = (caps[key] + sign * (MIN_SSDNA_MARGIN + 1) - pivot) * RISE
        projected = (position - origin + [0, 0, dz]) @ plan.rotation.T + plan.hinge
        return projected[2] / RISE

    period = HC_CROSSOVER_PERIOD if plan.hex_section else SQ_CROSSOVER_PERIOD
    shifts = {}
    projection = plan.beam.cosine * period
    for win in windows:
        delta = round((station(win.upper) - station(win.lower)) / projection)
        shifts[win.lower] = max(0, delta)
        shifts[win.upper] = max(0, -delta)
    aligned = []
    for turn in turns:
        a, b = turn.source, turn.target
        periods = min(shifts[a], shifts[b])
        new = turn.bp + sign * period * periods
        if (
            periods
            and next(
                legal_turns(axes[a], axes[b], sign, new, hc=bool(plan.hex_section)),
                None,
            )
            == new
        ):
            caps[a] = caps[b] = new
            turn = replace(turn, bp=new)
        aligned.append(turn)
    centers = [round((station(w.lower) + station(w.upper) - 1) / 2) for w in windows]
    return aligned, centers
