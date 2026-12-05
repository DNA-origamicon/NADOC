"""Outer-arm invariants for the current straight-arm, nested T construction."""

import numpy as np


def preserves_outer_sections(rows, depth, stem_layers):
    # A host layer must retain BOTH arms. Skipping a lower host layer or an
    # outer stem layer routes a vertical shaft through a retained horizontal arm.
    expected = {(i, i, -1) for i in range(depth)} | {
        (i, stem_layers - 1 - i, 1) for i in range(depth)
    }
    actual = [(p["host_layer"], p["stem_layer"], p["side"]) for p in rows]
    return len(actual) == 2 * depth and set(actual) == expected


def check_terminal_clearance(plan, arrangement):
    from backend.core.constants import SQUARE_HELIX_SPACING

    for row in arrangement["pairs"]:
        hosts = plan["host_layers"][row["host_layer"]][1]
        stems = plan["stem_layers"][row["stem_layer"]][1]
        order = lambda ids: sorted(
            ids, key=lambda h: float(plan["origins"][h] @ plan["w"])
        )
        for h, s in zip(order(hosts), order(stems)):
            center = plan["origins"][h] + plan["u"] * (
                (plan["origins"][s] - plan["origins"][h]) @ plan["u"]
            )
            ends = [plan["geo"][h, bp, "FORWARD"][1] for bp in plan["spans"][h]]
            lo, hi = sorted(float(p @ plan["u"]) for p in ends)
            at = float(center @ plan["u"])
            if min(at - lo, hi - at) < SQUARE_HELIX_SPACING:
                raise ValueError(
                    "The join would change a side end cross-section. Move the attachment farther from the end."
                )


def check_retained_sections(plan, keep):
    """Protect four complete native bp planes at each of the three outer ends."""
    for hid in plan["host"].helix_ids + plan["stem"].helix_ids:
        lo, hi = plan["spans"][hid]
        if hid in plan["host"].helix_ids:
            protected = list(range(lo, lo + 4)) + list(range(hi - 3, hi + 1))
        else:
            axis = plan["geo"][hid, lo, "FORWARD"][2]
            protected = (
                range(lo, lo + 4)
                if np.dot(axis, plan["v"]) > 0
                else range(hi - 3, hi + 1)
            )
        if any(not any(a <= bp <= b for a, b in keep[hid]) for bp in protected):
            raise ValueError(
                "The join would remove material from a protected outer cross-section."
            )
