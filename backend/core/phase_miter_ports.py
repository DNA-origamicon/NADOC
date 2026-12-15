"""Absolute bp stations at a phase-aware cut. Geometry never determines adjacency."""
from functools import lru_cache

from backend.core import phase_miter_honeycomb as hc
from backend.core.phase_miter import grid_index, table
from backend.core.phase_miter_depth import correction


@lru_cache(maxsize=8192)
def cuts(angle, pivot, depth, parity, honeycomb=False):
    if honeycomb:
        return tuple(map(int, hc.table().cuts[grid_index(angle, pivot, honeycomb=True), depth, parity]))
    if depth >= 8:
        return tuple(correction(angle, pivot, depth, parity)[:4])
    return tuple(map(int, table().cuts[grid_index(angle, pivot), depth, parity]))


def port_bounds(helix):
    """Inclusive seam interval on this half, from duplex anchor through the last tail base."""
    return _lane_bounds(helix.phase_miter)


def port_intervals(helix):
    """One interval per miter. A Join can have two on a single crossbar axis."""
    return tuple(_lane_bounds(lane) for lane in helix.miter_lanes)


def _lane_bounds(lane):
    depth, col = divmod(lane.lane, 8)
    parity = (depth + col) % 2
    if lane.transfer:
        left, right = lane.transfer.fixed, lane.transfer.moving
        counts = (len(lane.transfer.scaffold), len(lane.transfer.staple))
    else:
        left, right, *counts = cuts(lane.angle_deg, lane.position_bp, depth, parity, lane.version == 3)
    if lane.paired:
        port = lane.paired
        # Mirroring an arm changes the virtual direction independently of the grid.
        role = lane.transfer.donor % 2 ^ int(lane.moving)
        last = port.root_bp + port.step * counts[role]
        return min(port.root_bp, last), max(port.root_bp, last)
    pivot = lane.position_bp + (lane.grid_shift or (0, 0, 0))[2]
    if lane.moving:
        return pivot + right - counts[1 - parity], pivot + right
    return pivot - left, pivot - left + counts[parity]


def check_marks(helix, pivot, left, right, counts):
    """Keep both fitted tails and duplex anchors at ordinary single-copy sites."""
    parity = sum(helix.grid_pos) % 2
    a, b = pivot - left, pivot + right
    for mark in helix.loop_skips:
        if a <= mark.bp_index <= a + counts[parity] or b - counts[1 - parity] <= mark.bp_index <= b:
            raise ValueError(f"Loop/skip at bp {mark.bp_index} overlaps a fitted miter port. "
                             "Move the mark or the corner plane.")


def strand_slice(sequence, helix, reverse, first, last):
    """Slice in chemical order, including every insertion and omitting every deletion."""
    if not sequence:
        return sequence
    start = first + sum(m.delta for m in helix.loop_skips if m.bp_index < first)
    stop = last + 1 + sum(m.delta for m in helix.loop_skips if m.bp_index <= last)
    if reverse:
        start, stop = len(sequence) - stop, len(sequence) - start
    return sequence[start:stop]


def station_sequence(sequence, helix):
    """Return the ordinary copy at each global station for table matching and fitting."""
    if not helix.loop_skips:
        return sequence
    deltas = {m.bp_index: m.delta for m in helix.loop_skips}
    index = 0
    bases = []
    for bp in range(helix.length_bp):
        copies = 1 + deltas.get(bp, 0)
        bases.append(sequence[index] if copies else "-")
        index += copies
    return "".join(bases)
