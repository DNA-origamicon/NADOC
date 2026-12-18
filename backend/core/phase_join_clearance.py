"""Preflight retained duplexes in the native crossbar frame, before any IK."""

from collections import defaultdict
import ctypes as ct
import math
import numpy as np

from backend.core.phase_miter import RISE, PITCH
from backend.core.phase_join import stem_pivot
from backend.core.phase_join_azimuth import ports


class DuplexInterference(ValueError):
    def __init__(self, plan, stations):
        self.plan = plan
        self.stations = stations
        super().__init__(
            "The stem interferes with the crossbar. Choose a beam angle closer to 90° or change the depth."
        )


def _window(x, y, z, sine, cosine, lo, hi, length):
    """Clip the finite stem to the expanded host cylinder and its end planes.

    x is lateral distance, y is signed face distance. z is host station in nm.
    A 1.125 nm cylinder encloses each native duplex. Include both end residues
    of any O3'-P bond intersecting the candidate interval.
    """
    diameter = PITCH + 0.037
    if abs(x) >= diameter:
        return
    radius = math.sqrt(diameter**2 - x * x)
    a = (-radius - y) / sine
    b = (radius - y) / sine
    if cosine:
        u, v = (-diameter - z) / cosine, ((length - 1) * RISE + diameter - z) / cosine
        a = max(a, min(u, v))
        b = min(b, max(u, v))
    elif not -diameter <= z <= (length - 1) * RISE + diameter:
        return
    if b < a:
        return
    first = max(lo, math.floor(a / RISE) - 2)
    last = min(hi, math.ceil(b / RISE) + 2)
    if last < first:
        return
    u, v = z + first * RISE * cosine, z + last * RISE * cosine
    start = max(0, math.floor((min(u, v) - diameter) / RISE) - 1)
    end = min(length - 1, math.ceil((max(u, v) + diameter) / RISE) + 1)
    if start <= end:
        return start, end, first, last


def _strip(master, h, idx):
    q = master[sum(h.grid_pos) % 2, :, idx % master.shape[2]]
    q[..., 0] += h.axis_start.x
    q[..., 1] += h.axis_start.y
    q[..., 2] += idx[:, None, None] * RISE
    return q


def _curve_window(plan, axis, origin, lo, far):
    """Clip the whole arc against the finite rail, including a far-side hit."""
    if lo > far:
        return
    curve = plan.curve
    points = curve.rotation @ axis + curve.offset
    points += curve.rotation[:, :, 2] * (np.arange(plan.length) * RISE)[:, None]
    delta = points - origin
    unit = plan.stem_sign * plan.rotation[:, 2]
    along = delta @ unit
    width = PITCH + 0.037
    hit = np.flatnonzero(
        (np.sum(delta**2, axis=1) - along**2 < width**2)
        & (along >= lo * RISE - width)
        & (along <= far * RISE + width)
    )
    if not hit.size:
        return
    first = max(lo, math.floor((along[hit].min() - width) / RISE) - 1)
    last = min(far, math.ceil((along[hit].max() + width) / RISE) + 1)
    if first <= last:
        return (
            max(0, int(hit[0]) - 1),
            min(plan.length - 1, int(hit[-1]) + 1),
            first,
            last,
        )


def screen(design, plan, bp, engine):
    """Return forbidden (fixed,moving) cut rectangles and obstructed return stations.

    Cylinder overlap only identifies candidates. Test retained residue pairs
    inside each interval so touching cylinders at intentional miters stay legal.
    """
    check = engine.native.nadoc_join_contacts
    check.argtypes = [ct.c_int] * 4 + [ct.c_void_p] * 4
    check.restype = ct.c_int
    axes = {h.id: h for h in design.helices}
    host = [axes[k] for k in plan.host.helix_ids]
    xy = np.array([[h.axis_start.x, h.axis_start.y, 0.0] for h in host])
    targets = {}
    minimum = {}
    paired = {}
    cross = {}
    sign = plan.stem_sign
    pivot = stem_pivot(plan)
    beam = plan.beam
    for (h, s, side, layer, _), parity, port in ports(plan, bp):
        key = (side, port.slot if plan.azimuth else layer, parity)
        flank, height = port.flank, port.height
        nominal = (height + 1) * math.tan(math.radians(flank.angle / 2)) / RISE
        targets[key] = nominal
        minimum[key] = 1 if plan.curve else max(1, round(nominal) - 6)
        paired[s.id] = (key, flank.stem)
        cross[h.id, side] = (key, bp - side * flank.host)
    core = {}
    nicks = defaultdict(list)
    if plan.core:
        from backend.core.phase_join_residual import schedule

        turns, windows = schedule(plan, bp)
        for win, outgoing, incoming in windows:
            nicks[win.through].append((outgoing[2], incoming[2]))
        core = {
            hid: sign * (turn.bp - pivot)
            for turn in turns
            for hid in (turn.source, turn.target)
        }
        staple = {port[0]: port[1] for _, a, b in windows for port in (a, b)}
    blocked = defaultdict(set)
    returns = {}
    far = plan.stem_length - plan.pivot - 1
    for hid in plan.stem.helix_ids:
        s = axes[hid]
        lane, offset = paired.get(hid, (None, 0))
        lo = max(-plan.pivot, core.get(hid, offset + minimum.get(lane, 1)))
        origin = plan.hinge + plan.rotation @ (
            [s.axis_start.x, s.axis_start.y, 0.0] - plan.center
        )
        delta = origin - xy
        lateral = delta @ plan.lateral
        normal = delta @ plan.normal
        for j in np.flatnonzero(abs(lateral) < PITCH + 0.037):
            h = host[j]
            bounds = (
                _curve_window(plan, xy[j], origin, lo, far)
                if plan.curve
                else _window(
                    lateral[j],
                    normal[j],
                    origin[2],
                    beam.sine,
                    beam.cosine,
                    lo,
                    far,
                    plan.length,
                )
            )
            if not bounds:
                continue
            a, b, c, d = bounds
            # Only the two retained host half-axes can affect the new joint.
            for side in (1, -1) if (h.id, 1) in cross else (0,):
                root = None
                start, end = a, b
                if side:
                    other, root = cross[h.id, side]
                    if side == 1:
                        end = min(end, root - minimum[other])
                    else:
                        start = max(start, root + minimum[other])
                if start > end:
                    continue
                x = _strip(engine.master, h, np.arange(start, end + 1))
                if plan.curve:
                    rot = plan.curve.rotation[start : end + 1]
                    shift = plan.curve.offset[start : end + 1]
                    x = x @ rot[:, None].transpose(0, 1, 3, 2) + shift[:, None, None, :]
                # A through staple has a nick here. There is no O3'-P bond
                # across the nick, and HC rotates its receiving phosphate.
                links = np.ones((len(x), 2), np.uint8)
                for src, dst in nicks.get(h.id, ()):
                    direction = int(dst < src)
                    if start <= src <= end:
                        links[src - start, direction] = 0
                    if plan.hex_section and start <= dst <= end:
                        from backend.core.phase_join_phosphate import turned

                        old = _strip(engine.master, h, np.array([src]))[0, direction]
                        x[dst - start, direction] = turned(
                            x[dst - start, direction], old
                        )
                indices = np.sort(pivot + sign * np.arange(c, d + 1))
                y = _strip(engine.master, s, indices)
                y = (
                    y - plan.center - [0, 0, pivot * RISE]
                ) @ plan.rotation.T + plan.hinge
                if hid in core:
                    direction = 1 - sum(s.grid_pos) % 2
                    y[sign * (indices - staple[hid]) < 0, direction] = np.nan
                y = np.ascontiguousarray(y)
                x = np.ascontiguousarray(x)
                pairs = np.empty((4 * len(x) * len(y), 2), np.int32)
                count = check(
                    len(x),
                    len(y),
                    -side or 1,
                    sign,
                    x.ctypes.data,
                    y.ctypes.data,
                    links.ctypes.data,
                    pairs.ctypes.data,
                )
                for i, k in pairs[:count]:
                    station = int(sign * (indices[k] - pivot))
                    if lane is not None and side and other != lane:
                        # A foreign lane can clear the overlap at either cut.
                        # Constrain the port that needs the smaller departure
                        # from its nominal miter. Prefer the stem on ties.
                        cut = int(side * (root - start - i))
                        if cut - targets[other] < station - offset - targets[lane]:
                            blocked[other].add((cut, math.inf))
                            continue
                    if lane is None:
                        # A split host may still lose this station when trimmed.
                        if side:
                            blocked[other].add(
                                (int(side * (root - start - i)), math.inf)
                            )
                        else:
                            returns[hid] = max(station, returns.get(hid, station))
                    else:
                        fixed = (
                            int(side * (root - start - i))
                            if side and other == lane
                            else math.inf
                        )
                        blocked[lane].add((fixed, station - offset))
    return dict(blocked), returns
