"""Face-aligned square and honeycomb T layer correspondence.

Coordinates are queried from native geometry; molecular placement is unchanged.
"""

import numpy as np
from backend.core.cluster_join import _geometry, _scope_reason
from backend.core.corner_routing import occupied_duplex_spans
from backend.core.constants import SQUARE_HELIX_SPACING


def grouped(values, tolerance=0.05):
    groups = []
    for key, value in sorted(values.items(), key=lambda item: (item[1], item[0])):
        if not groups or abs(value - groups[-1][0]) > tolerance:
            groups.append((value, []))
        groups[-1][1].append(key)
    return groups


def layer_pairs(horizontal, vertical, depth):
    """Pair each bottom layer to opposing outer stem layers, then move inward."""
    maximum = min(len(horizontal), len(vertical) // 2)
    if type(depth) is not int or not 1 <= depth <= maximum:
        raise ValueError(
            f"Corner depth must be between 1 and {maximum} for these faces."
        )
    return [(horizontal[i], vertical[i], -1) for i in range(depth)] + [
        (horizontal[i], vertical[-1 - i], 1) for i in range(depth)
    ]


def plan_t_layers(design, body, *, match=True):
    honeycomb = design.lattice_type.value == 'HONEYCOMB' and body.algorithm_version == 6
    if body.algorithm_version == 6 and not honeycomb:
        raise ValueError('Join algorithm 6 requires a honeycomb lattice; use algorithm 5 for square lattices.')
    if design.lattice_type.value != 'SQUARE' and not honeycomb:
        raise ValueError("Corner-style T Join currently requires square lattices.")
    clusters = {c.id: c for c in design.cluster_transforms}
    if body.fixed_cluster_id == body.moving_cluster_id:
        raise ValueError("Choose different crossbar and stem clusters.")
    try:
        host, stem = (
            clusters[i] for i in (body.fixed_cluster_id, body.moving_cluster_id)
        )
    except KeyError as exc:
        raise ValueError("A selected cluster no longer exists.") from exc
    for cluster in (host, stem):
        reason = _scope_reason(design, cluster)
        if reason:
            raise ValueError(reason)
    ids = set(host.helix_ids) | set(stem.helix_ids)
    spans = occupied_duplex_spans(s for s in design.strands if not s.is_reference)
    geo = _geometry(design, ids)
    axes, origins = {}, {}
    for hid in ids:
        h = design.find_helix(hid)
        if h.grid_pos is None or h.loop_skips or h.native_residues:
            raise ValueError(
                "T Join needs straight, unmodified lattice duplexes."
            )
        if hid not in spans:
            raise ValueError(
                "T Join requires occupied duplexes on every selected helix."
            )
        lo, hi = spans[hid]
        keys = [
            (hid, bp, dr) for bp in range(lo, hi + 1) for dr in ("FORWARD", "REVERSE")
        ]
        if any(key not in geo for key in keys):
            raise ValueError(
                "T Join requires continuous paired material across each beam."
            )
        axis = geo[hid, hi, "FORWARD"][1] - geo[hid, lo, "FORWARD"][1]
        axis_length = np.linalg.norm(axis)
        if axis_length < 1e-8:
            raise ValueError("T Join requires a nonzero occupied beam length.")
        axis /= axis_length
        if any(abs(np.dot(geo[k][2], axis)) < 0.999999 for k in keys):
            raise ValueError("T Join currently requires straight beams.")
        axes[hid] = axis
        origins[hid] = (geo[hid, lo, "FORWARD"][1] + geo[hid, hi, "FORWARD"][1]) / 2
    u = axes[host.helix_ids[0]]
    v = axes[stem.helix_ids[0]]
    oblique = body.algorithm_version >= 5
    if not oblique and abs(np.dot(u, v)) > 1e-5:
        from backend.core.join_failures import JoinConstructionFailure
        raise JoinConstructionFailure(
            "T Join requires perpendicular, face-aligned beams; rotate the stem to 90° first.",
            code='unsupported-intersection-angle',
            details=dict(supported_angles_deg=[90],
                         axis_angle_deg=float(np.degrees(np.arccos(np.clip(u @ v, -1, 1)))),
                         reason='The layer planner and corner planes currently assume perpendicular beam axes.',
                         proves_geometric_impossibility=False),
        )
    if any(np.dot(axes[h], u) < 0.999999 for h in host.helix_ids) or any(
        np.dot(axes[h], v) < 0.999999 for h in stem.helix_ids
    ):
        raise ValueError(
            "Each beam must have consistently oriented parallel helix axes."
        )
    hc = np.mean([origins[h] for h in host.helix_ids], axis=0)
    sc = np.mean([origins[h] for h in stem.helix_ids], axis=0)
    if np.dot(hc - sc, v) < 0:
        v = -v
    from backend.core.join_oblique import transverse_frame, pair_center
    hn, sn, w = transverse_frame(u, v) if oblique else (v, u, np.cross(u, v))
    hg = grouped({h: float(origins[h] @ hn) for h in host.helix_ids})
    sg = grouped({h: float(origins[h] @ sn) for h in stem.helix_ids})

    def rectangular(groups, members, layer_axis):
        width = grouped({h: float(origins[h] @ w) for h in members})
        if len(groups) * len(width) != len(members):
            raise ValueError(
                "T Join requires rectangular, face-aligned lattice cross sections (no roll or missing cells)."
            )
        for _, row in groups:
            if len(row) != len(width) or any(
                len(set(row) & set(col)) != 1 for _, col in width
            ):
                raise ValueError("T Join requires complete rectangular lattice faces.")
        for g in (groups, width):
            if len(g) > 1 and not np.allclose(
                np.diff([x for x, _ in g]), SQUARE_HELIX_SPACING, atol=0.05
            ):
                raise ValueError(
                    "T Join requires square-lattice faces aligned with the join plane."
                )
        return width

    depth = body.corner_depth
    maximum_slices = min(len(hg), len(sg)//2)
    if len(sg) > 2*maximum_slices and maximum_slices == len(hg):
        maximum_slices -= 1
    if honeycomb:
        from backend.core.join_honeycomb import slice_count, matched_widths
        depth = slice_count(depth)
        maximum = maximum_slices / 2
        if body.corner_depth > maximum:
            raise ValueError(f'Maximum honeycomb corner depth for these faces and rotation is {maximum:g}.')
    else:
        hw = rectangular(hg, host.helix_ids, hn)
        sw = rectangular(sg, stem.helix_ids, sn)
        if len(hw) != len(sw) or not np.allclose([x for x, _ in hw], [x for x, _ in sw], atol=.05):
            raise ValueError('Align the beam faces across their common width; matching rows are required.')
    paired = layer_pairs(hg, sg, depth)
    if honeycomb:
        for (_, hosts), (_, stems), side in paired:
            if not matched_widths(hosts, stems, origins, w):
                from backend.core.join_failures import JoinConstructionFailure
                raise JoinConstructionFailure(
                    'The selected honeycomb half-layers do not align across the beam width. Choose a matching side face and end rotation.',
                    code='incompatible-honeycomb-widths', details=dict(corner_depth=body.corner_depth,
                    side=side, host_count=len(hosts), stem_count=len(stems), proves_geometric_impossibility=False))
    pairs = []
    for (height, hosts), (_, stems), side in paired:
        for h, s in zip(
            sorted(hosts, key=lambda h: origins[h] @ w),
            sorted(stems, key=lambda h: origins[h] @ w),
        ):
            center = origins[h] + u * ((origins[s] - origins[h]) @ u)
            pairs.append(dict(host=h, stem=s, side=side, center=center))
    plan = dict(
        host=host,
        stem=stem,
        geo=geo,
        spans=spans,
        origins=origins,
        u=u,
        v=v,
        w=w,
        host_layers=hg,
        stem_layers=sg,
        pairs=pairs,
        oblique=oblique,
        honeycomb=honeycomb,
        depth_slices=depth,
        maximum_corner_depth=maximum_slices*.5 if honeycomb else maximum_slices,
        host_normal=hn,
        stem_normal=sn,
    )
    if oblique:
        for pair in pairs:
            pair['center'] = pair_center(plan, pair['host'], pair['stem'])

    plan.update(
        deepest_host_layer=depth - 1, short_host_layer=depth
    )
    if match and body.algorithm_version >= 2:
        from backend.core.join_t_matcher import arrangement_catalog, apply_arrangement

        catalog = arrangement_catalog(
            design, plan, depth, version=body.algorithm_version
        )
        options = catalog["arrangements"]
        chosen = (
            next((a for a in options if a["id"] == body.arrangement_id), None)
            if body.arrangement_id
            else next(iter(options), None)
        )
        if chosen is None:
            raise ValueError(
                "Selected arrangement is unavailable for these faces, rotation and depth."
                if body.arrangement_id
                else catalog["reason"]
            )
        apply_arrangement(plan, chosen)
    elif match and body.arrangement_id:
        raise ValueError("Explicit arrangements require Join algorithm version 2.")
    return plan
