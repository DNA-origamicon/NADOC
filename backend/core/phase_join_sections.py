"""Discrete registration of square T-bar ports, before any bridge fitting."""

import numpy as np
from backend.core.models import Direction


class HostArmTooShort(ValueError):
    """The chosen attachment leaves too little of the crossbar for a flank."""


class DirectionConflict(ValueError):
    def __init__(self, pairs, roll, shift):
        super().__init__(
            "5′–5′ and 3′–3′ contacts. Rotate the stem or choose another face or end."
        )
        self.compatibility = dict(
            state="incompatible",
            kind="direction",
            reason=str(self),
            pairs=pairs,
            roll_deg=90 * roll,
            lateral_shift=shift,
        )


def _ports(host, moving, depth, span, sign, shift):
    # Each occupied outer stem site must have its reflected partner and
    # exactly one crossbar axis. Unused crossbar columns pass straight through.
    left, right, core = {}, {}, {}
    for (i, w), s in moving.items():
        if i < depth:
            left[depth - 1 - i, w] = s
        elif i >= span - depth:
            right[i - span + depth, w] = s
        else:
            core[i, w] = s
    if (depth and not left) or left.keys() != right.keys():
        return
    pairs, conflicts = [], []
    for side, flank in [(1, left), (-1, right)]:
        for (layer, w), s in sorted(flank.items()):
            h = host.get((depth - 1 - layer, w + shift))
            if not h:
                return
            pairs.append((h, s, side, layer, w))
            if (h.direction == s.direction) != (side == sign):
                conflicts.append(dict(host=h.id, stem=s.id, side=-side))
    # Opposite flanks of an odd-span stem have equal parity. Report the
    # conflicting ports even when its middle slice would be unpaired too.
    if conflicts and span % 2:
        return pairs, core, {}, conflicts
    through = {}
    for w in sorted({w for _, w in core}):
        h = host.get((depth, w + shift))
        if not h:
            return
        through[w] = h
    # An uncut host axis inside the stem's path would intersect the stem.
    occupied = {w for _, w in moving}
    if any(
        i < depth and w - shift in occupied and (depth - 1 - i, w - shift) not in left
        for i, w in host
    ):
        return
    for w, h in through.items():
        slices = sorted(i for i, col in core if col == w)
        if len(slices) % 2:
            return
        for j, i in enumerate(slices):
            s = core[i, w]
            # The lower slice takes the low-bp port. The upper takes the high one.
            if ((s.direction == Direction.FORWARD) == (sign < 0)) != (
                (h.direction == Direction.REVERSE) == (j % 2 == 0)
            ):
                conflicts.append(dict(host=h.id, stem=s.id, side=0))
    return pairs, core, through, conflicts


def section_options(
    axes,
    hxy,
    ends,
    sxy,
    normal,
    lateral,
    sign,
    depth,
    quarter_turns,
    *,
    lateral_layer=None,
    full_depth=False,
):
    z = np.array([0, 0, 1])
    top = max(hxy @ normal)
    host_radius = max(hxy @ lateral)
    host = {
        (round(top - q @ normal), round(q @ lateral + host_radius)): h
        for q, h in zip(hxy, axes, strict=True)
    }
    if depth > 1 + max(i for i, _ in host):
        raise ValueError("Corner depth exceeds the crossbar thickness.")
    conflict = None
    matched = False
    for roll, row in enumerate(
        [z, np.cross(sign * normal, z), -z, -np.cross(sign * normal, z)]
    ):
        if quarter_turns is not None and quarter_turns != roll:
            continue
        rotation = np.column_stack((np.cross(row, sign * normal), row, sign * normal))
        frame = sxy @ rotation.T
        radius = max(frame @ lateral)
        span = round(2 * max(frame @ z)) + 1
        if span < 2 * depth or (full_depth and depth and span != 2 * depth):
            continue
        moving = {
            (round(q @ z + (span - 1) / 2), round(q @ lateral + radius)): h
            for q, h in zip(frame, ends, strict=True)
        }
        # Register against occupied sites, including off-center narrower stems.
        # Search nearest the face center first. Never rotate a manual selection.
        ref = min(w for i, w in moving if i == 0)
        offsets = [w - ref for i, w in host if i == 0]
        for offset in sorted(offsets, key=lambda k: (abs(k + radius - host_radius), k)):
            if (
                lateral_layer is not None
                and offset + radius - host_radius != lateral_layer
            ):
                continue
            match = _ports(host, moving, depth, span, sign, offset)
            if match is None:
                continue
            pairs, core, through, mismatches = match
            shift = offset + radius - host_radius
            if mismatches:
                if conflict is None:
                    conflict = DirectionConflict(mismatches, roll, shift)
                continue
            matched = True
            yield (
                rotation,
                roll,
                top + 1 - depth,
                shift,
                span,
                round(2 * radius) + 1,
                pairs,
                core,
                through,
            )
    if full_depth and not matched and not conflict:
        raise ValueError(
            "A curved Join requires full depth with matching lateral ports. Try Auto roll."
        )
    if conflict and not matched:
        raise conflict


def register_sections(*args, **kwargs):
    for option in section_options(*args, **kwargs):
        return option
    raise ValueError(
        "The two flanks need matching ports and each residual pair needs a through helix. "
        "Change the stem rotation, depth or side face."
    )
