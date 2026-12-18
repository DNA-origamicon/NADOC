"""Surface-only square Phase-Aware Join. The scaffold and staple each
open a host bond and visit the two opposite ends of a stem pair.
"""

from collections import defaultdict
from uuid import uuid5, NAMESPACE_URL

import numpy as np
from scipy.spatial import cKDTree

from backend.core.cluster_join import _geometry
from backend.core.join_corner import shortest_seam
from backend.core.models import ForcedLigation, Direction
from backend.core.phase_join import _pose, stem_pivot
from backend.core.phase_join_routing import staple_windows
from backend.core.scaffold_reset import _set_helix_extent
from backend.core.topology_integrity import (
    domain_order_errors,
    occupancy_errors,
    junction_errors,
)


def _caps(plan, geo):
    # Walk inwards from duplex stock, stopping before the first collision
    # with the host. Never select a clear site on its opposite surface.
    tree = cKDTree(
        [
            p
            for (h, _, d), (_, p, _) in geo.items()
            if h in plan.host.helix_ids and d == "FORWARD"
        ]
    )
    caps = {}
    for h in plan.core.values():
        indices = (
            range(h.length_bp) if plan.stem_sign < 0 else range(h.length_bp - 1, -1, -1)
        )
        distances = tree.query([geo[h.id, i, "FORWARD"][1] for i in indices])[0]
        last = None
        for bp, distance in zip(indices, distances):
            if distance < 2.12:
                break
            last = bp
            if (bp - stem_pivot(plan)) * plan.stem_sign <= -abs(
                plan.beam.flank(1).stem
            ):
                break
        if last is None or abs(last - indices[0]) < 2:
            raise ValueError("Insufficient clear stem at the selected surface.")
        caps[h.id] = last
    return caps


def _schedule(plan, bp, geo, caps, tracks, anchors):
    windows = staple_windows(
        plan.through, plan.core, 0, bp, span=plan.span, beam=plan.beam
    )
    cuts = defaultdict(list)
    for w in windows:
        for scaffold in (True, False):
            key = w.through, scaffold

            def span(hid, i):
                a = tracks[key].domains[0].direction
                b = tracks[hid, scaffold].domains[0].direction
                return np.linalg.norm(
                    geo[w.through, i, a.value][0] - geo[hid, caps[hid], b.value][0]
                )

            def rank(i):
                a, b = span(w.lower, i), span(w.upper, i + 1)
                return max(a, b) + 0.3 * (a + b) + 0.08 * abs(i + 0.5 - w.center)

            center = round(w.center - 0.5)
            lo = max(1, center - 6, cuts[key][-1][0] + 2 if cuts[key] else 1)
            hi = min(plan.length - 3, center + 6)
            if lo > hi:
                raise ValueError("Move the residual cuts away from the host end.")
            if anchors is None:
                i = min(range(lo, hi + 1), key=rank)
            else:
                i = anchors.get(
                    (w.lower, tracks[w.lower, scaffold].domains[0].direction)
                )
                if i is None or not lo <= i <= hi:
                    raise ValueError("Invalid recorded surface cut.")
            cuts[key].append((i, w.lower, w.upper))
    return cuts


def drag(design, body, plan):
    from backend.core.phase_join_drag import drag_paths

    local = plan.curve.local if plan.curve and plan.curve.local is not None else design
    posed = local.model_copy(
        update=dict(cluster_transforms=[plan.host, _pose(plan)[0]])
    )
    return drag_paths(
        local, plan, body.attachment_bp, [], surface_caps=_caps(plan, _geometry(posed))
    )


def construct(design, body, seed, plan, *, recorded=None):
    if plan.curve and plan.curve.local is not None and design is not plan.curve.local:
        from backend.core.phase_join_repeat import compose

        local, report = construct(plan.curve.local, body, seed, plan, recorded=recorded)
        return compose(design, local, plan, seed, body.attachment_bp), report
    stem, delta = _pose(plan)
    posed = design.model_copy(update=dict(cluster_transforms=[plan.host, stem]))
    geo = _geometry(posed)
    caps = _caps(plan, geo)
    tracks = {(s.domains[0].helix_id, s.is_scaffold): s for s in design.strands}
    anchors = None
    if recorded is not None:
        anchors = {}
        for item in recorded:
            link = ForcedLigation.model_validate(item)
            if link.three_prime_helix_id in caps:
                anchors[link.three_prime_helix_id, link.three_prime_direction] = (
                    link.five_prime_bp
                )
            else:
                anchors[link.five_prime_helix_id, link.five_prime_direction] = (
                    link.three_prime_bp
                )
    windows = _schedule(plan, body.attachment_bp, geo, caps, tracks, anchors)
    links = []
    bridges = []
    strands = []

    def uid(key):
        return str(uuid5(NAMESPACE_URL, f"phase-zero/{seed}/{key}"))

    def connect(a, b, scaffold):
        src = a.helix_id, a.end_bp, a.direction.value
        dst = b.helix_id, b.start_bp, b.direction.value
        bridge = shortest_seam(src, dst, geo, 1, 16)
        links.append(
            ForcedLigation(
                id="phase-zero-" + uid((src, dst)),
                three_prime_helix_id=src[0],
                three_prime_bp=src[1],
                three_prime_direction=src[2],
                five_prime_helix_id=dst[0],
                five_prime_bp=dst[1],
                five_prime_direction=dst[2],
                extra_bases="T" * bridge["extra_bases"],
            )
        )
        bridges.append(
            dict(
                **bridge,
                role="attachment" if scaffold else "residual",
                strand_kind="scaffold" if scaffold else "staple",
                from_helix_id=src[0],
                to_helix_id=dst[0],
            )
        )

    far = plan.stem_length - 1 if plan.stem_sign == 1 else 0
    for (hid, scaffold), cuts in windows.items():
        strand = tracks.pop((hid, scaffold))
        dom = strand.domains[0]
        step = 1 if dom.direction == Direction.FORWARD else -1
        start = dom.start_bp
        prefix = []
        for j, (i, low, high) in enumerate(cuts[::step] + [(None, None, None)]):
            end = dom.end_bp if i is None else i + int(step < 0)
            if (end - start) * step < 1:
                raise ValueError("Overlapping surface cuts.")
            part = dom.model_copy(update=dict(start_bp=start, end_bp=end))
            path = prefix + [part]
            if prefix:
                connect(prefix[0], part, scaffold)
            if i is not None:
                # Open A→B and C→D, retaining A→D and C→B.
                d, c = (low, high) if step == 1 else (high, low)

                def tip(hid, into):
                    orig = tracks.pop((hid, scaffold)).domains[0]
                    a, b = (caps[hid], far) if into else (far, caps[hid])
                    if (a < b) != (orig.direction == Direction.FORWARD):
                        raise ValueError("Incompatible 5′–3′ surface ports.")
                    return orig.model_copy(update=dict(start_bp=a, end_bp=b))

                path.append(tip(d, True))
                connect(part, path[-1], scaffold)
                prefix = [tip(c, False)]
                start = end + step
            strands.append(
                strand.model_copy(
                    update=dict(
                        domains=path,
                        routing_seed=[],
                        id=strand.id if not j else uid((hid, scaffold, j)),
                    )
                )
            )
    if recorded is not None and recorded != [
        link.model_dump(mode="json") for link in links
    ]:
        raise ValueError("The recorded surface splices have changed.")
    axes = [
        _set_helix_extent(h, *sorted((caps[h.id], far))) if h.id in caps else h
        for h in design.helices
    ]
    result = posed.model_copy(
        update=dict(
            helices=axes, strands=[*tracks.values(), *strands], forced_ligations=links
        )
    )
    errors = (
        domain_order_errors(result) + occupancy_errors(result) + junction_errors(result)
    )
    if errors:
        raise ValueError(errors[0])
    return result, dict(
        valid=True,
        method=body.method,
        errors=[],
        warnings=[],
        arm_origins={},
        cuts=[],
        bridges=bridges,
        scaffold_count_before=len(design.scaffolds()),
        scaffold_count_after=len(result.scaffolds()),
        donor_world_delta=delta,
        roll_deg=plan.roll,
        lateral_shift=plan.shift,
        lateral_offset_nm=plan.lateral_offset_nm,
        donor_helix_ids=stem.helix_ids,
        connection_count=len(bridges),
        stem_returns=0,
        residual_staples=len(caps),
        attachment_bp=body.attachment_bp,
        intersection_angle_deg=plan.beam.angle,
        azimuth_deg=plan.azimuth,
        station_offset_nm=plan.station_offset_nm,
        corner_depth=0,
    )
