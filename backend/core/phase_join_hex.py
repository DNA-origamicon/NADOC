"""Honeycomb Join port registration on the actual projected lattice planes.

No molecular placement or selection of torsions here. Coordinates are in nm.
"""

from collections import defaultdict
from dataclasses import dataclass
import math
import numpy as np
from backend.core.constants import HONEYCOMB_LATTICE_RADIUS as R
from backend.core.lattice import honeycomb_position
from backend.core.phase_join_angle import Beam, Flank, RISE
from backend.core.phase_join_sections import DirectionConflict, HostArmTooShort
from backend.core.join_honeycomb import slice_count

Z = np.array([0.0, 0.0, 1.0])


def section(axes):
    xy = np.array([honeycomb_position(*h.grid_pos) for h in axes])
    center = (xy.min(0) + xy.max(0)) / 2
    return np.column_stack((xy - center, np.zeros(len(xy)))), np.r_[center, 0.0]


def _levels(values):
    # Resolve identical projections across the twelve faces without snapping
    # half-rows to whole-row spacing.
    return np.unique(np.round(values, 12), return_inverse=True)


@dataclass(frozen=True)
class HexSection:
    rotation: np.ndarray
    normal: np.ndarray
    lateral: np.ndarray
    shift: float
    roll: int
    offset: float
    layers: int
    span: int
    width: int
    pairs: list
    through: dict
    core: dict
    transverse: np.ndarray
    heights: np.ndarray

    def beam(self, angle):
        a = math.radians(angle)
        cos = 0.0 if angle == 90 else math.cos(a)
        return Beam(
            angle,
            math.sin(a),
            cos,
            self.heights[-1] + R,
            max(
                abs(self.transverse[self.layers - 1]),
                abs(self.transverse[-self.layers]),
            ),
            tuple(self.transverse),
        )

    def flank(self, beam, side, layer):
        # Intersect the actual two axes, even when the gaps between their
        # staggered planes differ. Express the result at a common depth
        # before adding the solver's half-angle term.
        i = self.layers - 1 - layer
        u = self.transverse[i if side > 0 else -1 - i]
        v = self.heights[layer]
        angle = beam.angle if side == 1 else 180 - beam.angle
        travel = v * (1.0 if angle == 90 else math.tan(math.radians(angle / 2)))
        host = -side * (beam.station(u) + v * beam.cosine / beam.sine) - travel
        stem = beam.shift(u) + v / beam.sine - travel
        a, b = round(host / RISE), round(stem / RISE)
        return Flank(angle, a, b, host - a * RISE, b * RISE - stem + beam.axial_offset)


def options(axes, ends, face, sign, depth, quarter_turns=None):
    """Yield registrations in auto-roll, nearest-lateral-shift order."""
    layers = slice_count(depth)
    angle = int(face.removeprefix("hc-")) * math.pi / 6
    normal = np.array([math.sin(angle), -math.cos(angle), 0.0])
    lateral = np.cross(normal, Z)
    host, _ = section(axes)
    stem, _ = section(ends)
    planes, ix = _levels(-host @ normal)
    if len(planes) < layers:
        return
    offset = -planes[layers - 1]
    heights = -planes[:layers][::-1] - offset

    # Integer keys represent projections only, not bp positions.
    def key(x):
        return round(x * 1.0e10)

    by_column = defaultdict(list)
    for h, i, x in zip(axes, ix, host @ lateral, strict=True):
        by_column[key(x)].append((int(i), h))
    for col in by_column.values():
        col.sort(key=lambda z: z[0])
    for roll, row in enumerate(
        [Z, np.cross(sign * normal, Z), -Z, -np.cross(sign * normal, Z)]
    ):
        if quarter_turns is not None and roll != quarter_turns:
            continue
        rotation = np.column_stack((np.cross(row, sign * normal), row, sign * normal))
        frame = stem @ rotation.T
        u, si = _levels(frame @ Z)
        if len(u) < 2 * layers:
            continue
        widths, wid = _levels(frame @ lateral)
        columns = defaultdict(list)
        for s, i, w in zip(ends, si, wid, strict=True):
            columns[int(w)].append((int(i), s))
        for col in columns.values():
            col.sort(key=lambda z: z[0])
        # A rigid lateral translation must serve every paired column.
        ref = next(w for w, c in columns.items() if c[0][0] == 0)
        candidates = {
            x - key(widths[ref]) for x, col in by_column.items() if col[0][0] == 0
        }
        for shift in sorted(candidates, key=lambda x: (abs(x), x)):
            pairs = []
            core = {}
            through = {}
            bad = []
            for w, c in sorted(columns.items()):
                x = key(widths[w]) + shift
                hc = by_column.get(x) or by_column.get(x - 1) or by_column.get(x + 1)
                if not hc:
                    break
                left = [(i, s) for i, s in c if i < layers]
                right = [
                    (len(u) - 1 - i, s) for i, s in reversed(c) if i >= len(u) - layers
                ]
                mid = [(i, s) for i, s in c if layers <= i < len(u) - layers]
                want = [i for i, h in hc if i < layers]
                if [i for i, s in left] != want or [i for i, s in right] != want:
                    break
                for flank, side in [(left, 1), (right, -1)]:
                    for (i, s), (_, h) in zip(flank, hc):
                        pairs.append((h, s, side, layers - 1 - i, w))
                        if (h.direction == s.direction) != (side == sign):
                            bad.append(dict(host=h.id, stem=s.id, side=-side))
                if mid:
                    if len(hc) <= len(left) or len(mid) % 2:
                        break
                    h = hc[len(left)][1]
                    through[w] = h
                    for j, (i, s) in enumerate(mid):
                        core[i, w] = s
                        if (h.direction == s.direction) != (
                            (j % 2 == 0) == (sign == 1)
                        ):
                            bad.append(dict(host=h.id, stem=s.id, side=0))
            else:
                if not pairs:
                    continue
                if bad:
                    yield DirectionConflict(bad, roll, shift / 1.0e10)
                else:
                    yield HexSection(
                        rotation,
                        normal,
                        lateral,
                        shift / 1.0e10,
                        roll,
                        offset,
                        layers,
                        len(u),
                        len(widths),
                        sorted(pairs, key=lambda p: (-p[2], p[3], p[4])),
                        through,
                        core,
                        u,
                        heights,
                    )


def register(host, stem, axes, ends, body):
    from backend.core.phase_join import Registration, STEM_ALLOWANCE
    from backend.core.phase_join_routing import stem_turns

    if not body.side_face.startswith("hc-"):
        raise ValueError("Select a honeycomb side face.")
    sign = 1 if body.end_face == "start" else -1
    _, hc = section(axes)
    _, sc = section(ends)
    length = ends[0].length_bp
    conflict = None
    failure = None
    for item in options(
        axes, ends, body.side_face, sign, body.corner_depth, body.quarter_turns
    ):
        if isinstance(item, DirectionConflict):
            if conflict is None:
                conflict = item
            continue
        beam = item.beam(body.intersection_angle_deg)
        rotation = beam.tilt(item.lateral) @ item.rotation
        hinge = (
            hc
            + item.offset * item.normal
            + item.lateral * item.shift
            + Z * (body.attachment_bp * RISE - beam.shift(beam.inset))
        )
        setbacks = [
            item.flank(beam, side, layer).stem for side, layer, _ in lane_keys(item)
        ]
        pivot = STEM_ALLOWANCE + max(0, -min(setbacks))
        if item.core:
            from math import ceil

            pivot = max(
                pivot,
                STEM_ALLOWANCE
                + max(
                    ceil(-beam.shift(item.transverse[i]) / RISE) for i, w in item.core
                ),
            )
            try:
                turns = stem_turns(
                    item.core,
                    sign,
                    (0 if sign == 1 else length - 1) + sign * pivot,
                    beam=beam,
                    span=item.span,
                )
            except ValueError as exc:
                failure = exc
                continue
            if beam.angle == 90:
                pivot = min(t.bp if sign == 1 else length - 1 - t.bp for t in turns) - 1
        return Registration(
            host,
            stem,
            sign,
            item.pairs,
            item.normal,
            item.lateral,
            hinge,
            rotation,
            sc,
            90 * item.roll,
            axes[0].length_bp,
            length,
            body.corner_depth,
            item.core,
            item.through,
            pivot,
            round(beam.radius / RISE),
            item.span,
            item.width,
            item.shift,
            beam,
            hex_section=item,
        )
    raise (
        failure
        or conflict
        or ValueError(
            "The selected honeycomb planes need matching widths, opposite directions and complete through pairs."
        )
    )


def lane_keys(item):
    return list(
        dict.fromkeys(
            (side, i, sum(h.grid_pos) % 2 ^ int(side < 0))
            for h, s, side, i, w in item.pairs
        )
    )


def placements(plan, bp):
    from backend.core.phase_join import stem_pivot
    from backend.core.phase_join_fit import solve

    item = plan.hex_section
    result = []
    for side, layer, p in lane_keys(item):
        flank = item.flank(plan.beam, side, layer)
        pivot = plan.pivot + flank.stem
        avail = (bp if side == 1 else plan.length - 1 - bp) - flank.host - 1
        if avail < 1:
            raise HostArmTooShort("Insufficient arm length for this honeycomb attachment.")
        if plan.stem_length - 2 - pivot < 1:
            raise ValueError("Insufficient arm length for this honeycomb attachment.")
        hframe = np.column_stack((side * plan.lateral, plan.normal, side * Z))
        sframe = item.rotation.T @ np.column_stack(
            (side * plan.lateral, -side * Z, plan.normal)
        )
        result.extend(
            solve(
                side,
                bp - side * flank.host,
                stem_pivot(plan) + plan.stem_sign * flank.stem,
                plan.stem_sign,
                hframe,
                sframe,
                [avail, plan.stem_length - 2 - pivot, pivot],
                1,
                flank=flank,
                retry=plan.retry,
                hex_lane=(p, item.heights[layer]),
                layer=layer,
                blocked=plan.blocked,
                compact=plan.compact,
                expand_ports=plan.expand_ports,
                recut=plan.recut,
            )
        )
    return result
