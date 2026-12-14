"""Offline azimuth pilot. Audit lookup keys and integer trims without placing atoms.

Run with python -m scripts.phase_miter_azimuth > directions.csv.
The 8×8 pivot bp ranges follow the two banks' native reference windows.
"""

from dataclasses import dataclass
import csv
import sys

import numpy as np

from backend.core import phase_miter as m
from backend.core.phase_miter_continuous import Index, depth, feature, station_limit


@dataclass(frozen=True)
class Frame:
    basis: np.ndarray  # columns are lateral, inward, forward
    xy: np.ndarray
    support: float
    projected: np.ndarray
    parity: np.ndarray
    phase_shift: float  # bp used only in the cyclic lookup coordinates


def register(cells, honeycomb, azimuth):
    """Use the outermost occupied axis as the pivot support. Coordinates in nm."""
    row, col = np.asarray(cells, dtype=int).T
    p = (row + col) % 2
    angle = np.deg2rad(azimuth % 360)
    c, s = np.cos(angle), np.sin(angle)
    basis = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    pitch = m.HONEYCOMB_COL_PITCH if honeycomb else m.PITCH
    xy = np.column_stack((col * pitch, depth(honeycomb, row, p), np.zeros(len(p))))
    projected = xy @ basis
    support = projected[:, 1].min()
    projected[:, 1] -= support
    twist = 360 * (2 / 21 if honeycomb else 3 / 32)
    return Frame(basis, xy, support, projected, p, -(azimuth % 360) / twist)


def limit(frame, hc, bp, length=673):
    right = length - 1 - bp
    if min(bp, right) < 1:
        return 0.0
    y = frame.projected[:, 1]
    k = np.array([station_limit(bp, right, hc, p) for p in frame.parity])
    axis = np.arctan2(m.RISE * min(bp, right), y)
    bank = np.arctan2(m.RISE * (k + 0.5), y + 1.0)
    return 2 * np.rad2deg(np.minimum(axis, bank).min())


def candidates(index, parity, turns, phase, u, count):
    """Return donor IDs, integer transfers and both trim and residue counts."""
    k = np.rint(u).astype(int)
    keys = np.empty((len(k), count), int)
    delta = np.empty_like(keys)
    for p, (tree, refs) in enumerate(index.trees):
        rows = parity == p
        if not rows.any():
            continue
        z = feature(index.hc, turns[rows], phase[rows], u[rows], k[rows])
        _, j = tree.query(z, k=count)
        rep, i = np.divmod(j.reshape(-1, count), len(refs))
        keys[rows] = 2 * i + p
        delta[rows] = k[rows, None] - refs[i] - np.array([0, 1, -1])[rep]
    cuts = index.bank.cuts.reshape(-1, 4)[keys]
    cuts[:, :, :2] += delta[:, :, None]
    return keys, delta, cuts


def fits(cuts, bp, length=673):
    left, right, ns, nt = np.moveaxis(cuts, -1, 0)
    return (
        (left >= 1)
        & (right >= 1)
        & (left <= bp)
        & (right <= length - 1 - bp)
        & (left + right >= np.maximum(ns, nt))
    )


def feasible_donor(index, parity, turn, phase, u, bp, length=673):
    """Filter all integer trim pairs before ranking. Only used on rare misses."""
    tree, refs = index.trees[parity]
    k = round(u)
    keys = 2 * np.tile(np.arange(len(refs)), 3) + parity
    delta = k - np.tile(refs, 3) - np.repeat([0, 1, -1], len(refs))
    cuts = index.bank.cuts.reshape(-1, 4)[keys]
    cuts[:, :2] += delta[:, None]
    valid = np.flatnonzero(fits(cuts, bp, length))
    if not len(valid):
        return None
    target = feature(index.hc, turn, phase, u, k)
    error = tree.data[valid] - target
    i = valid[np.argmin(np.sum(error * error, axis=1))]
    return keys[i], cuts[i]


def exact_keys(index, keys, delta, turns, phase, projected_depth):
    """Test if both ports match a donor without a continuous correction."""
    donor, slot = np.divmod(keys, 16)
    angle = (donor // index.period + 1) * 5
    y = depth(index.hc, slot // 2, slot % 2)
    offset = donor % index.period
    twist = 360 * (2 / 21 if index.hc else 3 / 32)
    residual = (y - projected_depth) * np.tan(np.deg2rad(turns / 2)) / m.RISE + delta
    match = (angle == turns) & (abs(residual) < 1e-9)
    for side in (-1, 1):
        match &= abs((twist * (phase - offset + side * delta) + 180) % 360 - 180) < 1e-8
    return match


def audit(index, azimuth):
    hc = index.hc
    frame = register(np.indices((8, 8)).reshape(2, -1).T, hc, azimuth)
    turn, offset, site = np.indices((30, index.period, 64)).reshape(3, -1)
    turn = 5 + turn * 5
    phase = offset + frame.phase_shift
    bp = (315 if hc else 256) + offset
    d = frame.projected[site, 1]
    p = frame.parity[site]
    u = (d + 1) * np.tan(np.deg2rad(turn / 2)) / m.RISE
    key, delta, cuts = candidates(index, p, turn, phase, u, 1)
    exact = exact_keys(index, key[:, 0], delta[:, 0], turn, phase, d)
    valid = fits(cuts[:, 0], bp)
    initial = valid.copy()
    bad = np.flatnonzero(~valid)
    if len(bad):
        _, _, choices = candidates(index, p[bad], turn[bad], phase[bad], u[bad], 400)
        valid[bad] = fits(choices, bp[bad, None]).any(1)
    retry = valid.copy()
    if len(bad):
        for move in [(-1, 0), (0, -1), (1, 0), (0, 1), (1, -1), (-1, 1)]:
            more = choices.copy()
            more[:, :, :2] += move
            retry[bad] |= fits(more, bp[bad, None]).any(1)
    filtered = retry.copy()
    for i in np.flatnonzero(~retry):
        filtered[i] = (
            feasible_donor(index, p[i], turn[i], phase[i], u[i], bp[i]) is not None
        )
    groups = len(set(zip(frame.projected[:, 1].round(10), frame.parity, strict=True)))

    def complete(mask):
        return int(mask.reshape(-1, 64).all(1).sum())

    return dict(
        lattice="honeycomb" if hc else "square",
        azimuth=azimuth,
        depth_nm=round(float(d.max()), 8),
        groups=groups,
        centered_upper_deg=np.floor(limit(frame, hc, 336) * 100) / 100,
        cases=len(site) // 64,
        exact=complete(exact),
        nearest=complete(initial),
        first_400=complete(valid),
        with_shifts=complete(retry),
        with_feasibility_filter=complete(filtered),
        sites=len(site),
        exact_sites=int(exact.sum()),
        nearest_sites=int(initial.sum()),
    )


def main():
    writer = None
    for hc in (False, True):
        index = Index(hc)
        for az in range(0, 360, 5):
            result = audit(index, az)
            if not writer:
                writer = csv.DictWriter(sys.stdout, fieldnames=list(result))
                writer.writeheader()
            writer.writerow(result)


if __name__ == "__main__":
    main()
