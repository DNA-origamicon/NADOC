"""Transient Join display in world nm. No document or residual insert construction."""

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.phase_join import FORWARD, stem_pivot, lane_keys
from backend.core.phase_join_fit import chains, ProvisionalCut
from backend.core.phase_miter import RISE


def drag_paths(design, plan, bp, records):
    """Clip cylinders to the actual retained roots. Show both fitted backbone paths."""
    from backend.core.phase_join_residual import schedule

    host = plan.host
    rotation = Rotation.from_quat(host.rotation).as_matrix()
    center = plan.center + stem_pivot(plan) * RISE * FORWARD

    def world(x, moving=False):
        if moving:
            x = (x - center) @ plan.rotation.T + plan.hinge
        return ((x - host.pivot) @ rotation.T + host.pivot + host.translation).tolist()

    def station(h, i):
        return np.array([h.axis_start.x, h.axis_start.y, i * RISE])

    chosen = set()
    cylinders = []
    tails = []
    hx = plan.hex_section
    slots = {key: i for i, key in enumerate(lane_keys(hx))} if hx else None
    for h, s, side, layer, _ in plan.pairs:
        parity = sum(h.grid_pos) % 2 ^ int(side < 0)
        slot = (
            slots[side, layer, parity]
            if hx
            else 2 * plan.depth * int(side < 0) + 2 * layer + parity
        )
        tr = records[slot]
        flank = hx.flank(plan.beam, side, layer) if hx else plan.beam.flank(side)
        f = bp - side * (flank.host + tr.fixed)
        t = stem_pivot(plan) + plan.stem_sign * (flank.stem + tr.moving)
        for axis, moving, direction, root in (
            (h, False, side, f),
            (s, True, plan.stem_sign, t),
        ):
            outer = axis.length_bp - 1 if (direction < 0) ^ moving else 0
            pt = station(axis, root)
            cylinders.append(
                [int(moving), world(station(axis, outer), moving), world(pt, moving)]
            )
            if not isinstance(tr, ProvisionalCut):
                tails.append((tr, moving, direction, root, pt))
            chosen.add(axis.id)

    intervals = {}
    if plan.core:
        turns, windows = schedule(plan, bp)
        tips = {hid: t.bp for t in turns for hid in (t.source, t.target)}
        for win, a, b in windows:
            for hid, anchor, index, _ in (a, b):
                intervals[hid] = [tips[hid], anchor]
                intervals.setdefault(win.through, []).append(index)
    for h in design.helices:
        if h.id in chosen:
            continue
        moving = h.id in plan.stem.helix_ids
        first, last = 0, h.length_bp - 1
        if moving:
            if plan.stem_sign == 1:
                first = tips[h.id]
            else:
                last = tips[h.id]
        lo, hi = first, first
        if h.id in intervals:
            lo = max(first, min(intervals[h.id]) - 1)
            hi = min(last, max(intervals[h.id]) + 1)
        for a, b, role in (
            (first, lo, int(moving)),
            (lo, hi, 2),
            (hi, last, int(moving)),
        ):
            if a < b:
                cylinders.append(
                    [role, world(station(h, a), moving), world(station(h, b), moving)]
                )
    paths = []
    fitted = chains(tails, bool(hx)) if tails else []
    for (_, moving, _, _, _), atoms in zip(tails, fitted, strict=True):
        paths.append(world(atoms[:, [0, 8]].reshape(-1, 3), moving))
    return dict(
        cylinders=cylinders,
        backbones=paths,
        roll_deg=plan.roll,
        lateral_shift=plan.shift,
    )
