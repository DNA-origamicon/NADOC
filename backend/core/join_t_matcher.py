"""Deterministic, bounded directed-polarity arrangements for face-aligned T joins.

This is a topology prefilter, not a claim of atomistic feasibility. Native miter,
short-link, clash and routing validation remains mandatory for the chosen layout.
"""

from itertools import combinations


def corner_rails(side, stem_high):
    for direction in ("FORWARD", "REVERSE"):
        host_from = (direction == "FORWARD") == (side < 0)
        stem_direction = "FORWARD" if (not host_from) == stem_high else "REVERSE"
        yield direction, stem_direction, host_from


def direction_rules():
    """Expose the native seam rule to the revision-bound interactive precheck."""
    return dict(
        version=1,
        rails=[
            dict(side=side, stem_high=high, connections=[
                dict(host_direction=hd, stem_direction=sd, host_from=host_from)
                for hd, sd, host_from in corner_rails(side, high)
            ])
            for side in (-1, 1) for high in (False, True)
        ],
    )


def scaffold_directions(design, spans):
    from backend.core.sequences import domain_bp_range

    occupied = {}
    for strand in design.strands:
        if strand.is_reference or not strand.is_scaffold:
            continue
        for domain in strand.domains:
            if domain.helix_id in spans:
                for bp in domain_bp_range(domain):
                    occupied.setdefault(domain.helix_id, {}).setdefault(bp, set()).add(
                        domain.direction.value
                    )
    result = {}
    for hid, (lo, hi) in spans.items():
        values = [occupied.get(hid, {}).get(bp, set()) for bp in range(lo, hi + 1)]
        directions = set().union(*values)
        if len(directions) == 1 and all(len(v) == 1 for v in values):
            result[hid] = next(iter(directions))
    return result


def arrangement_catalog(
    design, plan, depth, *, version=2, limit=128, search_limit=10000
):
    hg, sg = plan["host_layers"], plan["stem_layers"]
    if not 1 <= depth <= min(len(hg), len(sg) // 2):
        raise ValueError("Corner depth exceeds the available beam layers.")
    directions = scaffold_directions(design, plan["spans"])
    ordered = lambda ids: sorted(
        ids, key=lambda h: float(plan["origins"][h] @ plan["w"])
    )
    host_rows = [ordered(ids) for _, ids in hg]
    stem_rows = [ordered(ids) for _, ids in sg]
    compatible = {}
    for hi, hosts in enumerate(host_rows):
        for si, stems in enumerate(stem_rows):
            for side in (-1, 1):
                compatible[hi, si, side] = len(hosts) == len(stems) and all(
                    h in directions
                    and s in directions
                    and all(
                        (directions[h] == hd) == (directions[s] == sd)
                        for hd, sd, _ in corner_rails(
                            side,
                            bool(
                                plan["geo"][s, plan["spans"][s][0], "FORWARD"][2]
                                @ plan["v"]
                                > 0
                            ),
                        )
                    )
                    for h, s in zip(hosts, stems)
                )
    seen, options, rejected = set(), [], []

    def consider(rows):
        key = tuple(rows)
        if key in seen:
            return
        seen.add(key)
        if not all(compatible[row] for row in rows):
            if plan.get('honeycomb'):
                hi, si, side = next(row for row in rows if not compatible[row])
                unknown = any(h not in directions for h in host_rows[hi]+stem_rows[si])
                rejected.append(
                    'Honeycomb corner pairing requires complete, unambiguous scaffold directions.' if unknown else
                    f"Honeycomb directed-strand mismatch on the {'left' if side < 0 else 'right'} arm "
                    f'(side plane {hi+1}, end plane {si+1}). The opposed corners would connect scaffold to staple. '
                    'Choose another face, end or rotation; this coplanar arrangement cannot preserve both strand roles.'
                )
            return
        used_hosts = {h for h, _, _ in rows}
        short_layer = next(
            (i for i in range(max(used_hosts) + 1, len(hg)) if i not in used_hosts),
            None,
        )
        if len(sg) > 2 * depth and short_layer is None:
            return
        pairs = [dict(host_layer=h, stem_layer=s, side=side) for h, s, side in rows]
        if version >= 3:
            from backend.core.join_t_envelope import (
                preserves_outer_sections,
                check_terminal_clearance,
            )

            if not preserves_outer_sections(pairs, depth, len(sg)):
                return
            try:
                # Version 5 decides end clearance from the actual canonical
                # retained intervals, then screens the resulting atoms. The
                # older fixed-radius estimate rejects some usable end stations.
                if version < 5:
                    check_terminal_clearance(plan, {"pairs": pairs})
            except ValueError as exc:
                rejected.append(str(exc))
                return
        # Each side is ordered outer-to-inner; splitting the ordered stem slices
        # prevents reused columns and crossed left/right branch assignments.
        options.append(
            dict(
                id=f"m{version}:" + ";".join(f"{h},{s},{side}" for h, s, side in rows),
                status="polarity-compatible",
                pairs=pairs,
                short_host_layer=short_layer,
                label="Left "
                + ", ".join(f"{h + 1}→{s + 1}" for h, s, side in rows if side < 0)
                + " · Right "
                + ", ".join(f"{h + 1}→{s + 1}" for h, s, side in rows if side > 0),
            )
        )

    consider(
        [(i, i, -1) for i in range(depth)]
        + [(i, len(sg) - 1 - i, 1) for i in range(depth)]
    )
    count, truncated = 0, False

    # Lazy products keep large cross-sections bounded. Report truncation; never
    # represent a bounded search as proof that all possibilities were exhausted.
    def host_pairs():
        for left in combinations(range(len(hg)), depth):
            for right in combinations(range(len(hg)), depth):
                yield left, right

    for stems in [] if version >= 3 else combinations(range(len(sg)), 2 * depth):
        for left, right in host_pairs():
            if count >= search_limit or len(options) >= limit:
                truncated = True
                break
            count += 1
            consider(
                [(h, s, -1) for h, s in zip(left, stems[:depth])]
                + [(h, s, 1) for h, s in zip(right, reversed(stems[depth:]))]
            )
        if truncated:
            break
    return dict(
        arrangements=options,
        truncated=truncated,
        examined=count,
        reason=None
        if options
        else (
            rejected[0]
            if rejected
            else "No polarity-compatible nested arrangement preserves all three outer cross-sections. Mixed or incomplete scaffold directions are not inferred."
        ),
    )


def apply_arrangement(plan, arrangement):
    pairs = []
    for row in arrangement["pairs"]:
        hosts = plan["host_layers"][row["host_layer"]][1]
        stems = plan["stem_layers"][row["stem_layer"]][1]
        order = lambda ids: sorted(
            ids, key=lambda h: float(plan["origins"][h] @ plan["w"])
        )
        for h, s in zip(order(hosts), order(stems)):
            from backend.core.join_oblique import pair_center
            center = pair_center(plan, h, s)
            pairs.append(dict(host=h, stem=s, side=row["side"], center=center))
    plan.update(
        pairs=pairs,
        arrangement=arrangement,
        short_host_layer=arrangement["short_host_layer"],
        deepest_host_layer=max(p["host_layer"] for p in arrangement["pairs"]),
    )
    return plan
