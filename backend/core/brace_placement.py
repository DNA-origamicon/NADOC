"""Read-only placement choices for one face, independent of the opposite end."""

from collections import defaultdict

import numpy as np

from backend.core.brace import _arm, _depths, _station_bounds, _stock, _turn
from backend.core.models import LatticeType
from backend.core.phase_join import FORWARD
from backend.core.phase_join_hex import options
from backend.core.phase_join_sections import DirectionConflict, section_options


def _square_coordinates(axes):
    grid = np.array([h.grid_pos[::-1] for h in axes])
    return np.column_stack(
        (grid - (grid.min(0) + grid.max(0)) / 2, np.zeros(len(grid)))
    )


def placement(design, body):
    i = body.placement_end
    site = body.sites[i]
    cells = list(map(tuple, body.cells))
    if any(len(c) != 2 for c in cells) or len(set(cells)) != len(cells):
        raise ValueError("Choose unique lattice cells.")
    arm = _arm(design, site, i)
    stock, _ = _stock(design, cells, "placement", 33)
    roll = None if site.quarter_turns is None else _turn(i, site.quarter_turns)
    sign = 1 if i == 0 else -1
    square = design.lattice_type == LatticeType.SQUARE
    if square:
        host = _square_coordinates(arm.axes)
        stem = _square_coordinates(stock.helices)
        lateral = np.cross(arm.normal, FORWARD)
    lanes = {}
    # Reused faces can have gaps on just some tracks. Intersect the two
    # strand directions only on the host axes actually cut by this footprint.
    ids = set(arm.cluster.helix_ids)
    axes = [h for h in design.helices if h.id in ids]
    bounds = _station_bounds(axes)
    tracks = defaultdict(list)
    for strand in design.strands:
        for d in strand.domains:
            if d.helix_id in ids:
                tracks[d.helix_id, d.direction.value].append(
                    sorted((d.start_bp, d.end_bp))
                )

    def offer(shift, span, width, pairs, through):
        ranges = [bounds]
        for hid in {h.id for h, *_ in pairs} | {h.id for h in through.values()}:
            for direction in ("FORWARD", "REVERSE"):
                ranges = [
                    (max(a, c), min(b, d))
                    for a, b in ranges
                    for c, d in tracks[hid, direction]
                    if a <= d and c <= b
                ]
        if not ranges:
            return
        lane = lanes.setdefault(float(shift), dict(span=span, width=width, ranges=[]))
        merged = []
        for a, b in sorted(lane["ranges"] + ranges):
            if merged and a <= merged[-1][1] + 1:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        lane["ranges"] = merged

    for depth in _depths(design, arm, stock):
        if square:
            if depth % 1:
                raise ValueError("Square lattice depth requires whole layers.")
            try:
                for item in section_options(
                    arm.axes,
                    host,
                    stock.helices,
                    stem,
                    arm.normal,
                    lateral,
                    sign,
                    int(depth),
                    roll,
                ):
                    _, _, _, shift, span, width, pairs, _, through = item
                    offer(shift, span, width, pairs, through)
            except ValueError:
                continue
        else:
            for item in options(
                arm.axes, stock.helices, site.side_face, sign, depth, roll
            ):
                if not isinstance(item, DirectionConflict):
                    offer(item.shift, item.span, item.width, item.pairs, item.through)
    if not lanes:
        raise ValueError(
            "No matching lattice sites. Change the cross-section, depth or roll."
        )
    return dict(
        valid=True,
        provisional=True,
        preview_token=None,
        field="lateral_layer" if square else "lateral_nm",
        lanes=[dict(offset=k, **lanes[k]) for k in sorted(lanes)],
    )
