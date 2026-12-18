"""Transient Join display in world nm. No document or residual insert construction."""

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.phase_join import FORWARD, stem_pivot
from backend.core.phase_join_azimuth import ports
from backend.core.phase_join_fit import chains, ProvisionalCut
from backend.core.phase_miter import RISE


def drag_paths(design, plan, bp, records, *, surface_caps=None):
    """Clip cylinders to the actual retained roots. Show both fitted backbone paths."""
    from backend.core.phase_join_residual import schedule

    host = plan.curve.pose if plan.curve else plan.host
    rotation = Rotation.from_quat(host.rotation).as_matrix()
    center = plan.center + stem_pivot(plan) * RISE * FORWARD

    def world(x, moving=False):
        if moving:
            x = (x - center) @ plan.rotation.T + plan.hinge
        return ((x - host.pivot) @ rotation.T + host.pivot + host.translation).tolist()

    def station(h, i):
        return np.array([h.axis_start.x, h.axis_start.y, i * RISE])

    def segment(axis, first, last, role, moving):
        if plan.curve and not role:
            stations = np.unique(np.r_[np.arange(first, last, 4), last])
            rest = axis.axis_start.to_array() + stations[:, None] * RISE * FORWARD
            local = np.einsum("nij,nj->ni", plan.curve.rotation[stations], rest)
            points = world(local + plan.curve.offset[stations])
            cylinders.extend([0, p, q] for p, q in zip(points, points[1:]))
        else:
            cylinders.append(
                [
                    role,
                    world(station(axis, first), moving),
                    world(station(axis, last), moving),
                ]
            )

    chosen = set()
    cylinders = []
    tails = []
    hx = plan.hex_section
    for (h, s, side, _, _), _, port in ports(plan, bp):
        tr = records[port.slot]
        flank = port.flank
        f = bp - side * (flank.host + tr.fixed)
        t = stem_pivot(plan) + plan.stem_sign * (flank.stem + tr.moving)
        for axis, moving, direction, root in (
            (h, False, side, f),
            (s, True, plan.stem_sign, t),
        ):
            outer = axis.length_bp - 1 if (direction < 0) ^ moving else 0
            pt = station(axis, root)
            if plan.curve and not moving:
                segment(axis, min(root, outer), max(root, outer), 0, moving)
            else:
                cylinders.append(
                    [
                        int(moving),
                        world(station(axis, outer), moving),
                        world(pt, moving),
                    ]
                )
            if not isinstance(tr, ProvisionalCut):
                tails.append((tr, moving, direction, root, pt))
            chosen.add(axis.id)

    intervals = {}
    if surface_caps is not None:
        tips = surface_caps
    elif plan.core:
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
                segment(h, a, b, role, moving)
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
