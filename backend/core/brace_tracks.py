"""Compose two sets of directed Join cuts against the original host tracks."""

from uuid import uuid5, NAMESPACE_URL

from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.brace import BraceLocationError
from backend.core.phase_miter_ports import port_intervals
from backend.core.scaffold_reset import _set_helix_extent
from backend.core.topology_integrity import (
    domain_order_errors,
    junction_errors,
    occupancy_errors,
)


def _track(d):
    return d.helix_id, d.direction


def _clip(dom, base, locations):
    lo = max(min(dom.start_bp, dom.end_bp), min(base.start_bp, base.end_bp))
    hi = min(max(dom.start_bp, dom.end_bp), max(base.start_bp, base.end_bp))
    if hi <= lo:
        if locations:
            raise BraceLocationError(
                "The cuts leave insufficient duplex. Move the attachments farther apart.",
                *locations,
            )
        raise ValueError(
            "The two cuts leave insufficient shared duplex. Move the attachments farther apart."
        )
    a, b = (lo, hi) if dom.direction.value == "FORWARD" else (hi, lo)
    return dom.model_copy(update=dict(start_bp=a, end_bp=b))


def _paths(design, hosts, stock, results, seed, connected, close_scaffolds):
    source = {}
    owners = {}
    keep = []
    links = []
    for s in design.strands:
        if not s.domains or s.domains[0].helix_id not in hosts:
            keep.append(s)
            continue
        for d in s.domains:
            source[_track(d)] = d
            owners[d.helix_id, d.direction, d.start_bp] = s
        links.extend(zip(s.domains, s.domains[1:]))
    stem = {h.id for h in stock.helices}
    parts = []
    starts = {}
    stops = {}
    halves = {}
    for index, result in enumerate(results):
        for s in result.strands:
            links.extend(zip(s.domains, s.domains[1:]))
            for d in s.domains:
                key = _track(d)
                if d.helix_id in stem:
                    if key not in halves:
                        halves[key] = d
                        continue
                    base = halves.pop(key)
                else:
                    base = source[key]
                locations = (
                    ((0, 1) if connected else ()) if d.helix_id in stem else (index,)
                )
                part = _clip(d, base, locations)
                i = len(parts)
                starts[*key, part.start_bp] = i
                stops[*key, part.end_bp] = i
                parts.append(part)
    if halves or len(starts) != len(parts) or len(stops) != len(parts):
        raise ValueError("Incomplete or conflicting brace tracks.")
    prev = {}
    after = {}
    for a, b in links:
        i = stops.get((*_track(a), a.end_bp))
        j = starts.get((*_track(b), b.start_bp))
        if i is None or j is None or i in after or j in prev:
            raise ValueError("The brace would overwrite another connection.")
        after[i] = j
        prev[j] = i

    axes = {h.id: h for h in [*design.helices, *stock.helices]}
    used = set()

    def append(path, *, circular=False):
        d = path[0]
        role = axes[d.helix_id].direction == d.direction
        if any((axes[v.helix_id].direction == v.direction) != role for v in path):
            raise ValueError("A brace connection crosses strand classes.")
        owner = owners.get((*_track(d), d.start_bp))
        if owner and owner.id not in used:
            used.add(owner.id)
            keep.append(
                owner
                if path == owner.domains
                else owner.model_copy(update=dict(domains=path, routing_seed=[], circular=circular))
            )
        else:
            from backend.core.models import Strand, StrandType

            ident = str(
                uuid5(
                    NAMESPACE_URL,
                    f"brace/{seed}/{d.helix_id}/{d.start_bp}/{d.direction.value}",
                )
            )
            keep.append(
                Strand(
                    id=ident,
                    domains=path,
                    circular=circular,
                    routing_seed=[],
                    strand_type=StrandType.SCAFFOLD if role else StrandType.STAPLE,
                )
            )

    seen = set()
    for start in range(len(parts)):
        if start in prev:
            continue
        i = start
        path = []
        while i is not None:
            seen.add(i)
            path.append(parts[i])
            i = after.get(i)
        append(path)
    nicks = []
    for start in range(len(parts)):
        if start in seen:
            continue
        ring = []
        i = start
        while i not in seen:
            seen.add(i)
            ring.append(parts[i])
            i = after[i]
        # Preserve every corner edge. Use the midpoint as the sequence
        # origin for a circle or the physical nick for a linear strand.
        options = [
            (abs(d.end_bp - d.start_bp), -j)
            for j, d in enumerate(ring)
            if d.helix_id in stem
        ]
        if not options:
            raise ValueError("No brace domain available for the closed path.")
        _, j = max(options)
        k = -j
        d = ring[k]
        step = 1 if d.end_bp > d.start_bp else -1
        cut = d.start_bp + step * (abs(d.end_bp - d.start_bp) // 2)
        circular = close_scaffolds and axes[d.helix_id].direction == d.direction
        if not circular and (abs(cut - d.start_bp) < 2 or abs(d.end_bp - cut) < 3):
            raise BraceLocationError(
                "The brace has insufficient duplex for a midpoint nick.", 0, 1
            )
        if not circular and any(
            lo - 1 <= cut <= hi + 1 or lo - 1 <= cut + step <= hi + 1
            for result in results
            for lo, hi in port_intervals(result.find_helix(d.helix_id))
        ):
            raise BraceLocationError(
                "The midpoint nick overlaps a fitted corner.", 0, 1
            )
        append(
            [
                d.model_copy(update=dict(start_bp=cut + step)),
                *ring[k + 1 :],
                *ring[:k],
                d.model_copy(update=dict(end_bp=cut)),
            ],
            circular=circular,
        )
        if circular:
            continue  # Sequence origin only. The ordinary backbone bond stays intact.
        nicks.append(
            dict(
                helix_id=d.helix_id,
                direction=d.direction.value,
                three_prime_bp=cut,
                five_prime_bp=cut + step,
            )
        )
    return keep, nicks


def compose(design, stock, results, seed, *, connected, close_scaffolds=True):
    stem = {h.id for h in stock.helices}
    a, b = ({h.id: h for h in r.helices} for r in results)
    hosts = (a.keys() | b.keys()) - stem
    axes = []
    for h in design.helices:
        local = a.get(h.id) or b.get(h.id)
        if local and local.phase_miter:
            if h.phase_miter:
                apex = port_intervals(h)[0]
                ends = port_intervals(local)
                if (h.phase_miter.moving and ends[0][0] <= apex[1]) or (
                    not h.phase_miter.moving and ends[-1][1] >= apex[0]
                ):
                    raise BraceLocationError(
                        "Brace cuts overlap the existing apex. Increase the offset.",
                        0 if h.id in a else 1,
                    )
                h = h.model_copy(update=dict(brace_ports=local.miter_lanes))
            else:
                h = h.model_copy(
                    update=dict(
                        phase_miter=local.phase_miter,
                        phase_miter_right=local.phase_miter_right,
                    )
                )
        axes.append(h)
    for h in stock.helices:
        left, right = a[h.id], b[h.id]
        lo, hi = left.bp_start, right.bp_start + right.length_bp - 1
        if hi <= lo or (
            left.phase_miter
            and right.phase_miter
            and port_intervals(left)[0][1] >= port_intervals(right)[0][0]
        ):
            if connected:
                raise BraceLocationError(
                    "The two brace joins overlap. Increase the offsets.", 0, 1
                )
            raise ValueError("The two brace joins overlap. Increase the gap.")
        ports = left.miter_lanes + right.miter_lanes
        h = _set_helix_extent(h, lo, hi)
        if ports:
            h = h.model_copy(update=dict(phase_miter=ports[0], brace_ports=ports[1:]))
        axes.append(h)
    strands, nicks = _paths(design, hosts, stock, results, seed, connected, close_scaffolds)
    moving = results[1].cluster_transforms[0]
    result = design.model_copy(
        update=dict(
            helices=axes,
            strands=strands,
            cluster_transforms=[
                *(
                    moving if c.id == moving.id else c
                    for c in design.cluster_transforms
                ),
                results[0].cluster_transforms[1],
            ],
            crossovers=[x for r in results for x in r.crossovers],
            forced_ligations=[k for r in results for k in r.forced_ligations],
        )
    )
    expected = backbone_continuation_edges(design).union(
        *(backbone_continuation_edges(r) for r in results)
    )
    if backbone_continuation_edges(result) != expected:
        raise ValueError("A fitted corner connection was lost.")
    # Each end was screened in isolation. Check the actual 3′ to 5′ paths
    # after interval intersection and any midpoint nicks, including on replay.
    for check in (domain_order_errors, occupancy_errors, junction_errors):
        errors = check(result)
        if errors:
            raise ValueError(f"Brace attachment check failed. {errors[0]}")
    return result, nicks
