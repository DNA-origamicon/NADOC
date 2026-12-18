"""Compose two sets of directed Join cuts against the original host tracks."""

from collections import Counter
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


def _paths(
    design,
    hosts,
    stock_axes,
    results,
    seed,
    connected,
    close_scaffolds,
    stations,
    *,
    fresh=(),
):
    source = {}
    owners = {}
    keep = []
    links = []
    # A second cut replaces only the domain containing its attachment.
    # All other pieces (including earlier brace stock) retain their edges.
    untouched = []
    station = {
        h.id: (i, stations[i])
        for i, r in enumerate(results)
        for h in r.helices
        if h.id in hosts
    }
    # For a reused host, pass uncut lanes through unchanged. They can
    # already have a gap at this station on a different side of the beam.
    from backend.core.brace_hosts import joined_rail

    reuse = any(f.id.startswith("phase-zero-") for f in design.forced_ligations) or any(
        h.id in hosts and (h.brace_ports or h.phase_miter_right or joined_rail(h))
        for h in design.helices
    )
    counts = Counter(
        _track(d)
        for r in results
        for s in r.strands
        for d in s.domains
        if d.helix_id in hosts
    )
    replace_tracks = {
        k for k, n in counts.items() if k[0] in fresh or not reuse or n > 1
    }
    for s in design.strands:
        if not any(_track(d) in replace_tracks for d in s.domains):
            keep.append(s)
            continue
        domains = s.domains
        if s.circular:
            # A previous brace recorded a sequence origin inside its stock.
            # Restore that continuous domain before following the new paths.
            a, b = domains[-1], domains[0]
            step = 1 if a.direction.value == "FORWARD" else -1
            if (
                _track(a) != _track(b)
                or a.end_bp + step != b.start_bp
                or a.helix_id in hosts
            ):
                raise ValueError("Cannot preserve this circular strand origin.")
            domains = [a.model_copy(update=dict(end_bp=b.end_bp)), *domains[1:-1]]
            links.append((domains[-1], domains[0]))
        for d in domains:
            owners[d.helix_id, d.direction, d.start_bp] = s
            if _track(d) in replace_tracks:
                index, bp = station[d.helix_id]
                if d.helix_id in fresh or min(d.start_bp, d.end_bp) <= bp <= max(
                    d.start_bp, d.end_bp
                ):
                    if _track(d) in source:
                        raise BraceLocationError("Overlapping host tracks.", index)
                    source[_track(d)] = d
                    continue
            untouched.append(d)
        links.extend(zip(domains, domains[1:]))
    stem = {h.id for h in stock_axes}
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
                    if key not in replace_tracks:
                        continue
                    if key not in source:
                        raise BraceLocationError(
                            "Attachment overlaps an earlier cut. Move the station.",
                            index,
                        )
                    base = source[key]
                locations = (
                    ((0, 1) if connected else ()) if d.helix_id in stem else (index,)
                )
                part = _clip(d, base, locations)
                i = len(parts)
                starts[*key, part.start_bp] = i
                stops[*key, part.end_bp] = i
                parts.append(part)
    for d in untouched:
        starts[*_track(d), d.start_bp] = len(parts)
        stops[*_track(d), d.end_bp] = len(parts)
        parts.append(d)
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

    axes = {h.id: h for h in [*design.helices, *stock_axes]}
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
                else owner.model_copy(
                    update=dict(domains=path, routing_seed=[], circular=circular)
                )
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
            # Restore an untouched prior circle with its exact recorded origin.
            owner = owners.get((*_track(ring[0]), ring[0].start_bp))
            if not owner or not owner.circular or owner.id in used:
                raise ValueError("No brace domain available for the closed path.")
            used.add(owner.id)
            keep.append(owner)
            continue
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


def compose(design, stock, results, seed, *, connected, stations, close_scaffolds=True):
    stem = {h.id for h in stock.helices}
    a, b = ({h.id: h for h in r.helices} for r in results)
    hosts = (a.keys() | b.keys()) - stem
    axes = []
    for h in design.helices:
        local = a.get(h.id) or b.get(h.id)
        if local and local.phase_miter:
            if h.phase_miter:
                new = local.miter_lanes
                lo, hi = (p.paired.root_bp for p in new)
                if any(lo <= end and start <= hi for start, end in port_intervals(h)):
                    raise BraceLocationError(
                        "Brace cuts overlap an existing junction.",
                        0 if h.id in a else 1,
                    )
                if h.phase_miter.paired:
                    if h.phase_miter.moving:
                        end = h.phase_miter.paired
                        if lo <= end.root_bp if end.step < 0 else hi >= end.root_bp:
                            raise BraceLocationError(
                                "Brace overlaps the joined rail end.",
                                0 if h.id in a else 1,
                            )
                    h = h.model_copy(update=dict(brace_ports=h.brace_ports + new))
                    axes.append(h)
                    continue
                apex = port_intervals(h)[0]
                ends = port_intervals(local)
                if (h.phase_miter.moving and ends[0][0] <= apex[1]) or (
                    not h.phase_miter.moving and ends[-1][1] >= apex[0]
                ):
                    raise BraceLocationError(
                        "Brace cuts overlap the existing apex. Increase the offset.",
                        0 if h.id in a else 1,
                    )
                h = h.model_copy(update=dict(brace_ports=h.brace_ports + new))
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
    strands, nicks = _paths(
        design,
        hosts,
        stock.helices,
        results,
        seed,
        connected,
        close_scaffolds,
        stations,
    )
    moving = results[1].cluster_transforms[0]
    result = design.model_copy(
        update=dict(
            helices=axes,
            strands=strands,
            cluster_transforms=[
                *(
                    moving if not connected and c.id == moving.id else c
                    for c in design.cluster_transforms
                ),
                results[0].cluster_transforms[1],
            ],
            crossovers=[
                *design.crossovers,
                *(x for r in results for x in r.crossovers),
            ],
            forced_ligations=[
                *design.forced_ligations,
                *(k for r in results for k in r.forced_ligations),
            ],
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
