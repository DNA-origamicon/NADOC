"""Rigidly turn the two nonbridging oxygens of an HC cut phosphate."""

import numpy as np
from backend.core.phase_miter import _unit
from backend.core.phase_miter_fit import virtual
from backend.core.topology_integrity import forced_edge


def receivers(links):
    pairs = [forced_edge(link) for link in links]
    donors = {a for a, b in pairs}
    return {
        b: (h, bp - (1 if direction == "FORWARD" else -1), direction)
        for _, b in pairs
        for h, bp, direction in [b]
        if (h, bp - (1 if direction == "FORWARD" else -1), direction) in donors
    }


def turned(site, outgoing):
    # P and O5' lie on the rotation axis. The two signs give the same
    # angular distortion. Choose the one with greater clearance between
    # the returning terminal O3' and the original 3' end at the cut.
    origin = site[0]
    axis = _unit(site[3] - origin)
    v = site[1:3] - origin
    theta = np.deg2rad(6.0)
    parallel = (v @ axis)[:, None] * axis
    base = origin + parallel + np.cos(theta) * (v - parallel)
    delta = np.sin(theta) * np.cross(axis, v)
    options = np.repeat(site[None], 2, axis=0)
    options[0, 1:3] = base + delta
    options[1, 1:3] = base - delta
    return options[np.argmax(np.linalg.norm(virtual(options) - outgoing[8], axis=1))]
