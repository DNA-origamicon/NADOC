"""Register the two native duplexes of each Join port in a common bend frame."""

from dataclasses import dataclass, replace
import math

import numpy as np

from backend.core.phase_join_angle import Flank, PITCH, RISE
from backend.core.phase_join_hex import Z, lane_keys
from backend.core.phase_miter_frame import basis


MAX_STATION_OFFSET_NM = 0.01


def shift_station(plan, offset, *, placed_spoke=False):
    """Shift a skew hinge only. _skew_port resolves each actual host residual."""
    if not offset:
        return plan
    limit = RISE / 4 if placed_spoke else MAX_STATION_OFFSET_NM
    if (
        not plan.azimuth
        or (plan.depth and plan.core)
        or plan.station_offset_nm
        or type(offset) not in (int, float)
        or not abs(offset) <= limit
    ):
        raise ValueError(
            f"Station adjustment requires a full-depth skew Join within {limit:g} nm."
        )
    return replace(plan, hinge=plan.hinge + offset * Z, station_offset_nm=offset)


def turn(plan, azimuth):
    """Keep the selected face pivot, depth, roll and directed pairing fixed."""
    rotation = basis(azimuth)
    pivot = plan.hinge + plan.beam.inset * plan.normal
    # Only the transverse coordinates of the pivot matter for an axial turn.
    return replace(
        plan,
        azimuth=azimuth,
        normal=rotation @ plan.normal,
        lateral=rotation @ plan.lateral,
        rotation=rotation @ plan.rotation,
        hinge=pivot + rotation @ (plan.hinge - pivot),
    )


@dataclass(frozen=True)
class Port:
    slot: int
    flank: Flank
    height: float
    gap: float = 0.0


def _skew_port(plan, bp, slot, h, s, side, height):
    """Resolve closest approach and signed lateral gap without snapping axes.

    At the stem pivot the stem axis is displaced by delta from the crossbar
    at bp. Travel along the outgoing beam cancels the normal component. The
    axial component then gives the crossbar station. The native miter kernel
    already adds the half-angle travel on each arm, so remove it here.
    """
    beam = plan.beam
    delta = (
        plan.hinge
        + plan.rotation @ ([s.axis_start.x, s.axis_start.y, 0] - plan.center)
        - [h.axis_start.x, h.axis_start.y, bp * RISE]
    )
    t = -(delta @ plan.normal) / beam.sine
    angle = beam.angle if side == 1 else 180 - beam.angle
    travel = height * math.tan(math.radians(angle / 2))
    host = -side * (delta[2] + t * beam.cosine) - travel
    stem = t - travel
    a, b = round(host / RISE), round(stem / RISE)
    flank = Flank(angle, a, b, host - a * RISE, b * RISE - stem)
    return Port(slot, flank, height, side * (delta @ plan.lateral))


def ports(plan, bp, records=None):
    """Use the same transfer ordering for screening, preview, Apply and replay."""
    hx = plan.hex_section
    slots = (
        {k: i for i, k in enumerate(lane_keys(hx))} if hx and not plan.azimuth else None
    )
    for index, pair in enumerate(plan.pairs):
        h, s, side, layer, _ = pair
        parity = sum(h.grid_pos) % 2 ^ int(side < 0)
        height = hx.heights[layer] if hx else layer * PITCH
        if plan.curve:
            from backend.core.phase_join_curve import port_for

            port = port_for(plan, pair, bp, parity, records)
        elif plan.azimuth:
            port = _skew_port(plan, bp, index, h, s, side, height)
        elif hx:
            port = Port(
                slots[side, layer, parity], hx.flank(plan.beam, side, layer), height
            )
        else:
            slot = 2 * plan.depth * int(side < 0) + 2 * layer + parity
            port = Port(slot, plan.beam.flank(side), height)
        yield pair, parity, port


def centered_offset(plan, bp):
    """Minimize the largest lateral miss without changing any directed pair."""
    # Opposite flanks measure the same physical translation with opposite
    # signs. Undo that convention before balancing the two extreme gaps.
    gaps = [pair[2] * port.gap for pair, _, port in ports(plan, bp)]
    return -0.5 * float(min(gaps) + max(gaps))


def translated(plan, offset_nm):
    """Translate once from the registered face, in the turned lateral frame."""
    if (
        not plan.azimuth
        or plan.lateral_offset_nm
        or type(offset_nm) not in (int, float)
        or not offset_nm
        or not math.isfinite(offset_nm)
    ):
        raise ValueError("Invalid lateral Join offset.")
    return replace(
        plan,
        hinge=plan.hinge + offset_nm * plan.lateral,
        lateral_offset_nm=offset_nm,
    )


def placements(plan, bp):
    from backend.core.phase_join import stem_pivot
    from backend.core.phase_join_fit import solve
    from backend.core.phase_join_sections import HostArmTooShort

    # Face-aligned honeycomb lanes share one fit per layer and polarity.
    # Keep the original untilted basis exactly for these existing solutions.
    nominal = (
        plan.beam.tilt(plan.lateral).T @ plan.rotation
        if plan.azimuth
        else plan.hex_section.rotation
    )
    result = []
    for (_, _, side, layer, _), parity, port in ports(plan, bp):
        if port.slot < len(result):
            continue
        flank = port.flank
        pivot = plan.pivot + flank.stem
        avail = (bp if side == 1 else plan.length - 1 - bp) - flank.host - 1
        if avail < 1 or plan.stem_length - 2 - pivot < 1:
            if plan.azimuth:
                raise HostArmTooShort(
                    "Insufficient arm length for this azimuth and beam angle."
                )
            raise HostArmTooShort(
                "Insufficient arm length for this honeycomb attachment."
            )
        hframe = np.column_stack((side * plan.lateral, plan.normal, side * Z))
        sframe = nominal.T @ np.column_stack(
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
                hc=bool(plan.hex_section),
                single_lane=(parity, port.height),
                layer=port.slot if plan.azimuth else layer,
                gap=port.gap,
                retry=plan.retry,
                blocked=plan.blocked,
                compact=plan.compact,
                expand_ports=plan.expand_ports,
                recut=plan.recut,
            )
        )
    return result
