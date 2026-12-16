"""Continuous TT trim selection and chemically constrained projection.

Search only runs while preparing a command. The recorded template and torsion
increments replay independently of this kernel and of the KD-tree ordering.
"""

import ctypes as ct
import math
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile
from threading import Lock

import numpy as np
from scipy.spatial import cKDTree

from backend.core import phase_miter as m, phase_miter_fit as f
from backend.core.models import MiterTransfer

_lock = Lock()


@lru_cache(maxsize=2)
def _kernel(paired=False):
    path = Path(__file__).with_name("_phase_miter_continuous.so")
    try:
        lib = ct.CDLL(str(path)) if path.exists() else None
        if lib is None or (paired and not hasattr(lib, "nadoc_join_offset_solos")):
            with tempfile.TemporaryDirectory(prefix="nadoc-continuous-") as tmp:
                candidate = Path(tmp) / path.name
                source = (
                    Path(__file__).resolve().parents[2]
                    / "native/desktop/phase_miter_continuous.cpp"
                )
                subprocess.run(
                    [
                        "c++",
                        "-O3",
                        "-std=c++17",
                        "-fPIC",
                        "-shared",
                        str(source),
                        "-o",
                        str(candidate),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=45,
                )
                lib = ct.CDLL(str(candidate))
        fn = lib.nadoc_paired_miter if paired else lib.nadoc_registered_miter
    except (OSError, AttributeError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Continuous angles require the native miter library or a C++17 compiler."
        ) from exc
    fn.argtypes = [ct.c_int, ct.c_int, ct.c_int, ct.c_double, ct.c_int] + [
        ct.c_void_p
    ] * 13
    fn.restype = ct.c_int
    if paired:
        lib.nadoc_offset_paired_miter.argtypes = [ct.c_double, *fn.argtypes]
        lib.nadoc_offset_paired_miter.restype = ct.c_int
    return fn, lib


def depth(hc, r, p):
    return (
        r * m.HONEYCOMB_ROW_PITCH + p * m.HONEYCOMB_LATTICE_RADIUS
        if hc
        else r * m.PITCH
    )


def effective(hc, angle, r, p):
    return (depth(hc, r, p) + 1.0) * np.tan(angle * np.pi / 360) / m.RISE


def feature(hc, angle, o, u, k):
    # Angle, residual about the integer reference and both cyclic phases.
    # Triplicate around the half-station boundary so nearest queries cannot jump there.
    step = 2 * np.pi * (2 / 21 if hc else 3 / 32)
    fixed = step * (o - k)
    moving = step * (o + k)
    return port_feature(angle, u - k, fixed, moving)


def port_feature(angle, residual, fixed, moving):
    """Coordinates for lookup with independently registered port phases (radians)."""
    return np.stack(
        [
            angle * 0.020,
            residual * 0.54,
            0.83 * np.cos(fixed),
            0.83 * np.sin(fixed),
            0.83 * np.cos(moving),
            0.83 * np.sin(moving),
        ],
        axis=-1,
    )


class Index:
    def __init__(self, hc):
        self.hc = hc
        self.period = 21 if hc else 32
        self.bank = m.hc.table() if hc else m.table()
        self.trees = []
        a, o, r = np.indices((30, self.period, 8)).reshape(3, -1)
        a = 5 + 5 * a
        for p in range(2):
            u = effective(hc, a, r, p)
            nearest = np.rint(u).astype(int)
            feats = np.concatenate(
                [feature(hc, a, o, u, nearest + d) for d in [0, 1, -1]]
            )
            self.trees.append((cKDTree(feats), nearest))

    def query(self, t, o, count, heights, parity):
        if not 5 <= t < 180:
            raise ValueError("Outside valid turn or pivot phase.")
        order = np.empty((len(heights), count), np.int64)
        delta = np.empty_like(order)
        distance = np.empty_like(order, float)
        for p, (tree, ref) in enumerate(self.trees):
            rows = parity == p
            if not rows.any():
                continue
            u = (heights[rows] + 1.0) * np.tan(t * np.pi / 360) / m.RISE
            k = np.rint(u).astype(int)
            dist, j = tree.query(feature(self.hc, np.full(len(u), t), o, u, k), k=count)
            rep, ix = np.divmod(j, len(ref))
            order[rows] = ix * 2 + p
            delta[rows] = k[:, None] - ref[ix] - np.array([0, 1, -1])[rep]
            distance[rows] = dist
        cuts = self.bank.cuts.reshape(-1, 4)[order]
        cuts[:, :, :2] += delta[:, :, None]
        return order, cuts, distance


class Continuous(Index):
    def __init__(self, hc, *, paired=False):
        super().__init__(hc)
        self.body = np.ascontiguousarray(self.bank.body[:, 0])
        self.idx = np.ascontiguousarray(self.bank.index[:, :, 0], dtype=np.int64)
        self.master = np.ascontiguousarray(self.bank.master[:, :, :, 0])
        self.radii = f.library()[0][0].copy()
        self.y = depth(hc, np.arange(16) // 2, np.arange(16) % 2)
        self.fn, self.native = _kernel(paired)
        self.paired = paired

    def project(
        self, angle, offset, order, cuts, available, heights, registered, *, gap=0.0
    ):
        # A duplex port must survive on each arm. Filter candidates before solving,
        # so shorter arms can use another fit for the same turn.
        cuts[np.any(cuts[:, :, :2] > available[:, None, :], axis=2), :2] = 0
        lanes, count = order.shape
        shape = ((2,) if self.paired else ()) + self.master.shape
        if registered.shape != shape or registered.dtype != self.master.dtype:
            raise ValueError("Invalid miter arm registration.")
        q = np.zeros((lanes, 2, 7, 6))
        trace = np.zeros((lanes, count), np.int32)
        pick = np.full(lanes, -1, np.int32)
        args = [
            order,
            cuts,
            self.bank.cuts,
            self.master,
            self.body,
            self.idx,
            self.bank.torsions,
            self.radii,
            heights,
            registered,
            q,
            trace,
            pick,
        ]
        if not all(v.flags.c_contiguous for v in args):
            raise ValueError("Non-contiguous miter data.")
        inputs = (
            lanes,
            self.period,
            offset,
            angle,
            count,
            *(x.ctypes.data for x in args),
        )
        if gap and self.paired:
            status = self.native.nadoc_offset_paired_miter(gap, *inputs)
        else:
            status = self.fn(*inputs)
        if status < 0:
            raise ValueError("Invalid donor table index.")
        return trace, pick, q

    def solve(self, t, o, available, *, direction=0, frame=None):
        heights, parity, registered, phase = self.y, np.arange(16) % 2, self.master, o
        if frame is not None:
            heights, parity = frame.depths, frame.parity
            registered = np.ascontiguousarray(self.master @ frame.matrix)
            phase += frame.phase_shift
        order, cuts, dist = self.query(t, phase, 48, heights, parity)
        rank = np.argsort(
            dist + 0.022 * cuts[:, :, 2] + 0.003 * cuts[:, :, 3], axis=1, kind="stable"
        )
        pos = np.arange(len(heights))[:, None], rank
        order, cuts = order[pos], cuts[pos]
        trace, pick, q = self.project(t, o, order, cuts, available, heights, registered)
        occupied = available[:, 0] > 0
        if np.any(occupied & ~(trace == 4).any(1)):
            order, cuts = self.alternate(
                t, phase, order, cuts, trace, occupied, heights, parity
            )
            trace, pick, q = self.project(
                t, o, order, cuts, available, heights, registered
            )
        records = {}
        advisory = False
        for i in np.flatnonzero(occupied):
            j = pick[i]
            if j < 0:
                raise ValueError(
                    "No closed bridge fits the available arms at this angle and phase. Move the plane or reduce the angle."
                )
            advisory |= bool(trace[i, j] == 3)
            left, right, ns, nt = map(int, cuts[i, j])
            records[str(i)] = MiterTransfer(
                donor=int(order[i, j]),
                direction_deg=direction,
                depth_nm=float(heights[i]) if direction else None,
                fixed=left,
                moving=right,
                scaffold=q[i, 0, :ns].tolist(),
                staple=q[i, 1, :nt].tolist(),
            ).model_dump(mode="json")
        return records, advisory

    def alternate(self, t, o, order, cuts, trace, occupied, heights, parity):
        # Keep every successful lane. Only broaden search on the unsuccessful depth.
        width = 400
        ids = np.tile(order[:, 0, None], (1, width))
        choices = np.tile(cuts[:, 0, None, :], (1, width, 1))
        for lane in range(len(heights)):
            if not occupied[lane]:
                continue
            wins = np.flatnonzero(trace[lane] == 4)
            if len(wins):
                j = wins[0]
                ids[lane, 0] = order[lane, j]
                choices[lane, 0] = cuts[lane, j]
                continue
            p = parity[lane]
            tree, refs = self.trees[p]
            u = (heights[lane] + 1.0) * np.tan(t * np.pi / 360) / m.RISE
            k = int(round(u))
            # Each row is (extra fixed trim, extra moving trim).
            ab = np.array([[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1], [1, -1], [-1, 1]])
            a, b = ab.T
            z = feature(
                self.hc, np.full(len(a), t), o + (b - a) * 0.5, u, k + (a + b) * 0.5
            )
            ds, j = tree.query(z, k=144)
            rep, ix = np.divmod(j, len(refs))
            keys = ix * 2 + p
            delta = k - refs[ix] - np.array([0, 1, -1])[rep]
            cand = self.bank.cuts.reshape(-1, 4)[keys]
            cand[:, :, :2] += delta[:, :, None] + ab[:, None, :]
            cost = (
                ds
                + 0.075 * abs(a - b)[:, None]
                + 0.022 * cand[:, :, 2]
                + 0.003 * cand[:, :, 3]
            )
            rank = np.argsort(cost.ravel(), kind="stable")[:width]
            ids[lane] = keys.ravel()[rank]
            choices[lane] = cand.reshape(-1, 4)[rank]
            # Re-ranking must never lose a closed bridge with advisory contacts.
            fallback = np.flatnonzero(trace[lane] == 3)
            if len(fallback):
                ids[lane, -1] = order[lane, fallback[0]]
                choices[lane, -1] = cuts[lane, fallback[0]]
        return ids, choices


@lru_cache(maxsize=2)
def _engine(honeycomb):
    return Continuous(honeycomb)


def station_limit(left, right, honeycomb, parity):
    """Maximum possible rounded reference station across all bank entries.

    These are the nondominated pairs of reference station minus setback,
    including the adjacent phase images and asymmetric retries. See the
    exhaustive bank test and the matching slider in phase_miter_limits.js.
    """
    common = max(min(left + 4, right + 5), min(left + 5, right + 4))
    if honeycomb:
        return common
    return max(common, min(left + 6, right + 2) if parity else min(left + 2, right + 6))


def turn_limit(left, right, honeycomb, row, parity, *, height=None):
    if min(left, right) < 1:
        return 0.0
    if height is None:
        height = depth(honeycomb, row, parity)
    station = station_limit(left, right, honeycomb, parity)
    return 2 * math.degrees(
        min(
            math.atan2(min(left, right) * m.RISE, height),
            math.atan2((station + 0.5) * m.RISE, height + 1.0),
        )
    )


def fit(design, angle, bp, honeycomb, direction=0):
    from dataclasses import replace
    from backend.core.phase_miter_frame import register

    frame = None
    if direction:
        frame = register([h.grid_pos for h in design.helices], honeycomb, direction)
        # Reuse a placement only when projected depth and strand parity agree.
        _, first, groups = np.unique(
            np.column_stack((frame.depths.round(10), frame.parity)),
            axis=0,
            return_index=True,
            return_inverse=True,
        )
        groups = groups.ravel()
        frame = replace(frame, depths=frame.depths[first], parity=frame.parity[first])

    outside = min(h.grid_pos[0] for h in design.helices)
    available = np.zeros((len(frame.depths) if frame else 16, 2), dtype=np.int64)
    for i, h in enumerate(design.helices):
        r, c = h.grid_pos
        lane = 2 * (r - outside) + (r + c) % 2
        if lane >= 16:
            raise ValueError("Continuous turns support up to eight row positions.")
        if frame:
            lane = groups[i]
        right = h.length_bp - 1 - bp
        if bp < 1 or right < 1:
            raise ValueError("Keep at least one bp on each side of the plane.")
        if angle > turn_limit(
            bp,
            right,
            honeycomb,
            r - outside,
            (r + c) % 2,
            height=frame.depths[lane] if frame else None,
        ):
            raise ValueError(
                "The miter plane lies beyond an arm. Move the plane or reduce the angle."
            )
        available[lane] = [bp, min(right, available[lane, 1] or right)]
    with _lock:
        engine = _engine(honeycomb)
    records, advisory = engine.solve(
        angle, bp % engine.period, available, direction=direction, frame=frame
    )
    if frame:
        records = {h.id: records[str(groups[i])] for i, h in enumerate(design.helices)}
    return records, advisory
