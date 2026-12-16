"""Paired T miters in two right-handed frames."""

from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from backend.core import phase_miter as m
from backend.core.phase_miter_continuous import Continuous, port_feature
from backend.core.phase_miter_replay import transfer_chains
from backend.core.models import MiterTransfer
from backend.core.phase_join_pairs import PairedLookup
from backend.core.phase_join_retry import (
    BridgeSearchError,
    retry_candidates,
    retry_lane,
)


# The shifted queries spend the same native IK budget as the first pass.
_PHASE_BUDGET = 400
_TWIST = 6 * np.pi / 32


@dataclass(frozen=True)
class ProvisionalCut:
    """A screened cylinder endpoint without a fitted bridge. Display only."""

    fixed: int
    moving: int


def _drag_fit(lookup, ports):
    """Bound the independent search by distinct cuts, not donor count."""
    seen = set()
    for a, b in ports:
        f, h = int(a), int(b)
        if (f, h) in seen:
            continue
        seen.add((f, h))
        fit = lookup.solve(f, h, compact=False)
        if fit:
            return fit
        if len(seen) >= 6:
            break
    return ProvisionalCut(*map(int, ports[0]))


@lru_cache(2)
def engine(hc=False):
    return Continuous(hc, paired=True)


def registry(orientation, sign, index, offset=0.0, hc=False):
    # Native template indexed by virtual polarity, direction and bp relative to the anchor.
    bank = m.hc.table() if hc else m.table()
    period = bank.master.shape[2]
    p, d, b = np.indices((2, 2, period))
    native = bank.master[p ^ (sign < 0), d ^ (sign < 0), (index + sign * b) % period, 0]
    result = native @ orientation
    result[..., 2] += offset
    return result


def _phase_candidates(e, angle, p, left, right, r, k):
    """Query both phases at centers k, retaining the true trim residual from r."""
    twist = 4 * np.pi / 21 if e.hc else _TWIST
    depth = len(r)
    tree, refs = e.trees[p]
    a, b = np.array([(i, j) for i in range(-2, 3) for j in range(-2, 3)]).T
    f = k[:, None] + a
    g = k[:, None] + b
    v = (left[p] - f) * twist
    w = (right[p] + g) * twist
    feat = port_feature(np.full_like(v, angle), r[:, None] - (f + g) / 2, v, w)
    dist, ix = tree.query(feat, k=32)
    rep, ix = np.divmod(ix, len(refs))
    keys = ix * 2 + p
    cand = e.bank.cuts.reshape(-1, 4)[keys]
    corr = k[:, None, None] - refs[ix] - np.array([0, 1, -1])[rep]
    cand[:, :, :, 0] += corr + a[None, :, None]
    cand[:, :, :, 1] += corr + b[None, :, None]
    cost = (
        dist
        + 0.11 * (abs(a) + abs(b))[None, :, None]
        + 0.025 * cand[:, :, :, 2]
        + 0.004 * cand[:, :, :, 3]
    )
    rank = cost.reshape(depth, -1).argsort(kind="stable")[:, :_PHASE_BUDGET]
    keys = keys.reshape(depth, -1)[np.arange(depth)[:, None], rank]
    return keys, cand.reshape(depth, -1, 4)[np.arange(depth)[:, None], rank]


def _shifted_search(
    e, angle, p, height, reg, limits, left, right, blocked=(), **projection
):
    """Re-query phases near the hinge, then rank the registered cuts for both strands."""
    from backend.core.phase_join_retry import _port_distances

    # The first pass samples a 5 x 5 grid at the geometric trim. Recompute
    # both donor phases at the displaced centers, keeping the same pivot.
    r = (height + 1.0) * np.tan(np.deg2rad(angle / 2)) / m.RISE
    k = int(np.rint(r))
    orders, options = _phase_candidates(
        e, angle, p, left, right, np.full(2, r), k - np.array([6, 4])
    )
    order = orders.ravel()
    cuts = options.reshape(-1, 4)
    fixed, moving, ns, nt = cuts.T
    longest = np.maximum(ns, nt)
    # Final registered cuts, including donor offsets, must respect the same
    # reach envelope as retry_lane and the slider's six-base relief.
    valid = (
        (np.minimum(fixed, moving) >= max(1, k - 6))
        & (np.maximum(fixed, moving) <= k + 17)
        & (fixed <= limits[0])
        & (moving <= limits[1])
        & (fixed + moving >= longest)
        & (moving + limits[2] >= longest)
    )
    for f, h in blocked:
        valid &= (fixed > f) | (moving > h)
    if not valid.any():
        return None
    ds, dt = _port_distances(angle, p, height, reg, fixed, moving)
    half = np.deg2rad(angle / 2)
    # Near 180 degrees a mismatch in trims moves the ports apart much
    # faster than translating both cuts together. Preserve phase rank on ties.
    score = (
        m.RISE * np.sin(half) * abs(fixed - moving)
        + abs((fixed + moving) / 2 - (k - 3)) * m.RISE * np.cos(half) * 2
        + 0.5 * (abs(ds / ns - 0.39) + abs(dt / nt - 0.39))
        + 2 * np.maximum(0, np.maximum(ds / ns, dt / nt) - 0.5)
        + 0.10 * (np.arange(len(order)) % orders.shape[1] / orders.shape[1])
        + 0.03 * ns
        + 0.01 * nt
    )
    # The grids overlap. Keep the highest ranked instance of each
    # (donor, fixed cut, moving cut, scaffold length, staple length).
    ranked = np.argsort(score, kind="stable")
    ranked = ranked[valid[ranked]]
    _, first = np.unique(
        np.column_stack((order[ranked], cuts[ranked])), axis=0, return_index=True
    )
    keep = ranked[np.sort(first)[:_PHASE_BUDGET]]
    trace, pick, q = e.project(
        angle,
        0,
        order[keep][None],
        cuts[keep][None],
        np.array([limits[:2]]),
        np.array([height]),
        reg,
        **projection,
    )
    # Leave advisory placements to the broad search if none are clear.
    if pick[0] < 0 or trace[0, pick[0]] != 4:
        return None
    chosen = keep[pick[0]]
    return order[chosen], cuts[chosen], q[0], True


def solve(
    side,
    host_bp,
    stem_bp,
    stem_sign,
    host_basis,
    stem_basis,
    limits,
    depth,
    *,
    flank,
    retry=False,
    single_lane=None,
    hc=False,
    gap=0.0,
    layer=None,
    blocked=None,
    compact=False,
    expand_ports=False,
    recut=None,
):
    e = engine(True) if hc else engine()
    twist = 4 * np.pi / 21 if hc else _TWIST
    reg = np.array(
        [
            registry(
                host_basis,
                side,
                host_bp,
                flank.host_residual,
                hc,
            ),
            registry(stem_basis, stem_sign, stem_bp, flank.stem_residual, hc),
        ]
    )
    heights = (
        np.array([single_lane[1]])
        if single_lane
        else np.repeat(np.arange(depth) * m.PITCH, 2)
    )

    # Closest donor phases on each side of a paired cut, measured after registration.
    def phase(a):
        x = a[:, 0, 0, 8, :2]
        return np.arctan2(x[..., 1], x[..., 0])

    delta = phase(reg[0]) - phase(reg[1])
    left = (phase(reg[0]) - phase(e.master)) / twist
    right = left - np.angle(np.exp(1j * delta)) / twist
    # Measure both phases about their own axes before translating the stem
    # into the common frame used for distance ranking and chemical closure.
    projection = {"gap": gap} if gap else {}
    if gap:
        reg[1, ..., 0] += gap
    orders = []
    options = []
    slope = 1.0 if flank.angle == 90 else np.tan(np.deg2rad(flank.angle / 2))
    for p in [single_lane[0]] if single_lane else range(2):
        r = ((heights if single_lane else heights[p::2]) + 1.0) * slope / m.RISE
        k = np.rint(r).astype(int)
        donors, candidates = _phase_candidates(e, flank.angle, p, left, right, r, k)
        orders.append(donors)
        options.append(candidates)
    order = np.stack(orders, 1).reshape(len(heights), -1)
    cuts = np.stack(options, 1).reshape(len(heights), -1, 4)
    cuts[cuts[:, :, 1] - np.maximum(cuts[:, :, 2], cuts[:, :, 3]) < -limits[2], :2] = 0
    dragging = blocked is not None and not compact
    selected = {}
    guards = []
    for i, height in enumerate(heights):
        parity = single_lane[0] if single_lane else i % 2
        key = (side, layer if single_lane else i // 2, parity)
        guard = () if blocked is None else blocked.get(key, ())
        guards.append(guard)
        if blocked is None:
            continue

        # Use the phase index for cuts only. Independent torsion searches
        # share these ports, and only a jointly clear pair is accepted.
        fixed, moving = cuts[i, :, :2].T
        nominal = round((height + 1) * slope / m.RISE)
        valid = (
            (fixed >= max(1, nominal - 6))
            & (moving >= max(1, nominal - 6))
            & (fixed <= limits[0])
            & (moving <= limits[1])
        )
        for a, b in guard:
            valid &= (fixed > a) | (moving > b)
        cuts[i, ~valid, :2] = 0
        options = np.flatnonzero(valid)
        if dragging:
            ports = cuts[i, options, :2]
            if not len(ports):
                recovery = retry_candidates(
                    e, flank.angle, parity, height, reg, limits, guard
                )
                if recovery is None:
                    raise BridgeSearchError(
                        "No clear initial trim. Release to check alternate cuts."
                    )
                ports = recovery[1][:, :2]
            lookup = PairedLookup(e, flank.angle, height, parity, reg, limits, gap=gap)
            selected[i] = _drag_fit(lookup, ports)
            continue
        if not len(options):
            continue
        # The grazing recovery pass may also advance residual returns. Keep
        # its phase-ranked trim decision in place before independent fitting.
        if flank.angle >= 165 and not retry:
            continue
        lookup = PairedLookup(e, flank.angle, height, parity, reg, limits, gap=gap)
        f, h = map(int, cuts[i, options[0], :2])
        fit = lookup.solve(f, h, compact=False)
        if fit is not None:
            selected[i] = fit
    if dragging:
        return [selected[i] for i in range(len(heights))]
    # No donor projection for lanes already solved independently.
    pending = np.array([i for i in range(len(heights)) if i not in selected], dtype=int)
    pick = np.full(len(heights), -1, dtype=int)
    q = np.zeros((len(heights), 2, 7, 6))
    trace = np.zeros(order.shape, np.int32)
    if len(pending):
        trace[pending], pick[pending], q[pending] = e.project(
            flank.angle,
            0,
            order[pending],
            cuts[pending],
            np.tile(limits[:2], (len(pending), 1)),
            heights[pending],
            reg,
            **projection,
        )
    if retry or flank.angle >= 165:
        # On the second pass retain every clean lane of the first pass.
        for row in pending[~(trace[pending] == 4).any(axis=1)]:
            parity = single_lane[0] if single_lane else row % 2
            result = None
            if pick[row] < 0 and not retry:
                continue
            if flank.angle >= 165:
                result = _shifted_search(
                    e,
                    flank.angle,
                    parity,
                    heights[row],
                    reg,
                    limits,
                    left,
                    right,
                    guards[row],
                    **projection,
                )
            if result is None:
                result = retry_lane(
                    e,
                    flank.angle,
                    parity,
                    heights[row],
                    reg,
                    limits,
                    blocked=guards[row],
                    **projection,
                )
            if result is None:
                continue
            donor, cut, steps, clear = result
            if pick[row] < 0 or clear:
                order[row, 0], cuts[row, 0], q[row] = donor, cut, steps
                pick[row] = 0
                trace[row, 0] = 4 if clear else 3

    def alternative(i, exclude=None):
        parity = single_lane[0] if single_lane else i % 2
        options = retry_candidates(
            e, flank.angle, parity, heights[i], reg, limits, guards[i]
        )
        if options is None:
            return None
        lookup = PairedLookup(e, flank.angle, heights[i], parity, reg, limits, gap=gap)
        seen = set()
        for row in options[1]:
            ports = tuple(map(int, row[:2]))
            if ports == exclude or ports in seen:
                continue
            seen.add(ports)
            candidate = lookup.solve(*ports, compact=False)
            if candidate is not None:
                return candidate
            if len(seen) == 16:
                break
        return None

    if expand_ports:
        for i in pending[pick[pending] < 0]:
            found = alternative(i)
            if found is None:
                break
            selected[i] = found
        pending = [i for i in pending if i not in selected]
    if np.any(pick[pending] < 0):
        raise BridgeSearchError(
            "No closed bridge fits this T. Move the attachment or lengthen the arms."
        )
    fits = []
    for i, j in enumerate(pick):
        if i in selected:
            fits.append(selected[i])
            continue
        fixed, moving, ns, nt = cuts[i, j]
        fits.append(
            MiterTransfer(
                donor=int(order[i, j]),
                fixed=int(fixed),
                moving=int(moving),
                scaffold=q[i, 0, :ns].tolist(),
                staple=q[i, 1, :nt].tolist(),
            )
        )
    if blocked is not None:
        for i, fit in enumerate(fits):
            parity = single_lane[0] if single_lane else i % 2
            lookup = PairedLookup(
                e, flank.angle, heights[i], parity, reg, limits, gap=gap
            )
            # Look for independent rescue at a fallback cut and refine only
            # after motion stops. Never lengthen a clear pair in refinement.
            if i not in selected and (trace[i, pick[i]] != 4 or flank.angle >= 165):
                found = lookup.solve(fit.fixed, fit.moving, compact=False)
                if found:
                    fits[i] = fit = found
            if compact:
                shorter = lookup.solve(fit.fixed, fit.moving, compact=True)
                if shorter and (
                    len(shorter.scaffold) + len(shorter.staple),
                    len(shorter.scaffold),
                ) <= (len(fit.scaffold) + len(fit.staple), len(fit.scaffold)):
                    fits[i] = shorter
    if recut:
        for i in range(len(heights)):
            key = (
                (side, layer, single_lane[0]) if single_lane else (side, i // 2, i % 2)
            )
            if key in recut:
                found = alternative(i, recut[key])
                if found is not None:
                    fits[i] = found
    return fits


def chains(records, hc=False):
    # Each record is the donor, whether the tail belongs to the stem,
    # the native track sign, actual root station and physical axis origin.
    donor, di, sign, bp = np.array(
        [(fit.donor, int(moving), s, b) for fit, moving, s, b, _ in records]
    ).T
    p = donor % 2
    role = di ^ p
    bank = m.hc.table() if hc else m.table()
    curr = bank.master[p ^ (sign < 0), di ^ (sign < 0), bp % bank.master.shape[2], 0]
    curr += np.array([r[-1] for r in records])[:, None]
    increments = (
        rec[0].staple if track else rec[0].scaffold for rec, track in zip(records, role)
    )
    chain, n = transfer_chains(hc, donor, p, role, curr, increments)
    return [ch[:size] for ch, size in zip(chain, n)]


def paired_sites(helices):
    """Project each tail in its native lattice frame, before any cluster transforms."""
    ports = [(h, spec) for h in helices for spec in h.miter_lanes if spec.paired]
    if not ports:
        return {}
    records = []
    for h, spec in ports:
        port = spec.paired
        records.append(
            (
                spec.transfer,
                spec.moving,
                port.step * (-1 if spec.moving else 1),
                port.root_bp,
                [
                    h.axis_start.x,
                    h.axis_start.y,
                    h.axis_start.z + (port.root_bp - h.bp_start) * m.RISE,
                ],
            )
        )
    result = {}
    for (h, spec), chain in zip(
        ports, chains(records, ports[0][1].version == 3), strict=True
    ):
        port = spec.paired
        direction = "FORWARD" if port.step == 1 else "REVERSE"
        for j, xyz in enumerate(chain, 1):
            result[h.id, port.root_bp + j * port.step, direction] = (xyz, 0)
    return result
