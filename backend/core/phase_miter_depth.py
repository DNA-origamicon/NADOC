"""Reviewed TT corrections for depths 8–15. No fitting occurs during replay.

A record contains fixed/moving setbacks, two tail lengths, reference angle,
reference pivot, reference row/column and the two lists of six joint rotations.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from backend.core.phase_miter import PITCH, RISE, _articulate, _frame, _unit, reconstruct, table

DEPTH_DIGEST = "22531b3b3c5d82c1ca105b20ead28993581ec355a452e7ea8e2daecd919cdf6f"


@lru_cache(maxsize=1)
def _records():
    raw = (Path(__file__).with_name("data") / "phase_miter_depth_v1.json").read_bytes()
    if sha256(raw).hexdigest() != DEPTH_DIGEST:
        raise ValueError("The miter depth correction table failed its integrity check.")
    return json.loads(raw)


def correction(angle, bp, depth, parity):
    record = _records().get(f"{angle}/{bp % 32}/{depth}/{parity}")
    if record is None:
        raise ValueError(f"No verified miter for depth {depth}, parity {parity}, "
                         f"{angle}° at offset {bp % 32}.")
    return record


def check_coverage(cells, angle, bp):
    """Isolated two-helix controls do not certify intermediate neighbors."""
    outside = min(r for r, c in cells)
    columns = {}
    for r, c in cells:
        columns.setdefault(c, set()).add(r - outside)
    for col, depths in columns.items():
        for depth in depths:
            if depth < 8:
                continue
            correction(angle, bp, depth, (outside + depth + col) % 2)
            if angle == 90 and bp % 32 and not depths <= {0, 15}:
                raise ValueError("This 90° offset covers only depths 0 and 15 in the deep column.")


def _site(row, col, bp, direction):
    template = table().master[(row + col) % 2, direction, bp % 32, 0]
    return template + [col * PITCH, row * PITCH, bp * RISE]


def _sugar_frame(atoms):
    return _frame(_unit(atoms[7] - atoms[8]), atoms[5] - atoms[7])


@lru_cache(maxsize=256)
def deep_chain(angle, pivot, depth, column, di):
    """Register a donor on the terminal sugar and apply the saved rotations."""
    parity = (depth + column) % 2
    f, m, ns, nt, turn, ref, r, c, qs, qt = correction(angle, pivot, depth, parity)
    role = di ^ parity
    n, angles = (nt, qt) if role else (ns, qs)
    xyz, start, counts = reconstruct(turn, ref, "TT")
    path = 2 * (8 * r + c) + role
    if counts[path] != n or (r + c) % 2 != parity:
        raise ValueError("Incompatible miter depth reference.")
    old = _site(r, c, int(start[path]), di)
    root = pivot + m if di else pivot - f
    target = _site(depth, column, root, di)
    z = (xyz[path, :n] - old[8]) @ _sugar_frame(old).T @ _sugar_frame(target) + target[8]
    for j, q in enumerate(angles):
        prev = z[j - 1] if j else target
        _articulate(z[j:].reshape(1, -1, 3), prev[8:9], _unit(prev[7:8] - prev[8:9]), np.array([q]))

    # Check O3′ to P in a shared frame before any design mutation.
    ca, sa = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    rotation = np.array([[1., 0., 0.], [0., ca, -sa], [0., sa, ca]])
    tip = z[-1, 8] - [0., 0., pivot * RISE]
    other = pivot - f if di else pivot + m
    phosphorus = _site(depth, column, other, di)[0] - [0., 0., pivot * RISE]
    gap = (tip @ rotation - phosphorus) if di else (tip - phosphorus @ rotation)
    if not abs(np.linalg.norm(gap) - .1607) < 1e-8:
        raise ValueError("Miter depth attachment check failed.")
    z.setflags(write=False)
    return z, root
