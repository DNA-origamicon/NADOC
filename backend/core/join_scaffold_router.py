"""Route around authored Join and Corner bonds instead of freezing their entire strands.

A directed backbone graph preserves every original nucleotide and forced bond.
Lattice end turns may extend into ssDNA; interior crossovers are reciprocal seams.
A bounded integer solve chooses one connected path, with cuts excluding detached
cycles. No partial route is accepted or written back to the document.
"""

from collections import defaultdict
import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from backend.core.models import Direction, Domain, HalfCrossover
from backend.core.routing_identity import crossover
from backend.core.sequences import domain_bp_range
from backend.core.topology_integrity import forced_edge, slot
from backend.core.scaffold_safety import RoutingIntegrityError
from backend.core.corner_scaffold_policy import corner_routing_links, corner_endpoints, crossover_clear


def _has_connections(design):
    from backend.core.scaffold_connections import enabled, scaffold_connections
    return bool(scaffold_connections(design)) if enabled() else bool(corner_routing_links(design))


class _SeamPreferenceSearchBound(RoutingIntegrityError):
    pass


def _route_component(design, result_type, *, seams=True):
    from backend.core.corner_scaffold_policy import prefer_centered_corner_seams, bound_corner_end_turns
    centered = prefer_centered_corner_seams() and _has_connections(design)
    bounded_ends = bound_corner_end_turns() and _has_connections(design)
    try:
        return _route_component_impl(design, result_type, seams=seams, centered=centered, bounded_ends=bounded_ends)
    except _SeamPreferenceSearchBound:
        from backend.core.corner_scaffold_policy import corner_routing_version, retry_incomplete_seam_preference
        process_id = ('auto_scaffold_corner_v7' if bounded_ends else 'auto_scaffold_corner_v6' if centered else
                      'auto_scaffold_corner_v5' if retry_incomplete_seam_preference() else 'auto_scaffold_corner_v4')
        links = [link.id for link in corner_routing_links(design)]
        with corner_routing_version(3, links):
            out, result = _route_component_impl(design, result_type, seams=seams, centered=centered, bounded_ends=bounded_ends)
        out = out.copy_with(crossovers=[
            xo.model_copy(update={'process_id': process_id})
            if xo.process_id == 'auto_scaffold_corner_v3' else xo
            for xo in out.crossovers])
        result.warnings.append(
            'The two-interior-crossovers-per-helix search reached its deterministic '
            'work limit; retained complete paired-seam routing. A route meeting '
            'the preference may still exist.')
        return out, result


def _isolated_circles(scaffolds, edges, junctions, pairs, seams, head):
    """Keep only explicit circles unreachable even in the legal candidate graph.

    A reciprocal pair can splice a ring into the main route. A protected,
    short track may have no such site. Never waive connectivity for a new
    cycle or a detached linear path.
    """
    circles = [s for s in scaffolds if s.circular]
    if not circles:
        return set(), set()
    neighbors = defaultdict(list)
    for i, (a, b) in enumerate(edges):
        if i in junctions and i not in seams and not pairs[a[0], b[0], a[1]][1]:
            continue
        neighbors[a].append(b)
        neighbors[b].append(a)
    reachable = {head}
    pending = [head]
    while pending:
        for other in neighbors[pending.pop()]:
            if other not in reachable:
                pending.append(other)
                reachable.add(other)
    keep, slots = set(), set()
    for strand in circles:
        keys = {slot(d.helix_id, bp, d.direction)
                for d in strand.domains for bp in domain_bp_range(d)}
        if keys.isdisjoint(reachable):
            keep.add(strand.id)
            slots.update(keys)
    return keep, slots


def _route_component_impl(design, result_type, *, seams=True, centered=False, bounded_ends=False):
    from backend.core.constants import HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD
    from backend.core.crossover_positions import (
        crossover_allowed,
        scaffold_seam_positions,
    )
    from backend.core.flexible_segments import derive_flexible_connections
    from backend.core.models import LatticeType
    from backend.core.scaffold_invariants import (
        _staple_coverage,
        _staple_clearance,
        scaffold_routing_invariants,
    )
    from backend.core.scaffold_reset import _set_helix_extent
    from backend.core.seamed_router import (
        _scaf_nb,
        _nick_bp,
        _HC_SCAF_BOW_RIGHT,
        _SQ_SCAF_BOW_RIGHT,
    )
    from backend.core.topology_integrity import junction_errors

    from backend.core.corner_scaffold_policy import optimized_corner_routing, unpaired_interior_crossovers
    optimized = optimized_corner_routing() and _has_connections(design)
    from backend.core.corner_scaffold_policy import (
        distributed_corner_seams, minimum_seamed_crossovers, interior_scaffold_crossovers,
    )
    distributed = optimized and distributed_corner_seams()
    from backend.core.corner_scaffold_policy import prefer_single_helix_seam, continuous_scaffold_tracks, retry_incomplete_seam_preference
    single_seam = distributed and prefer_single_helix_seam()
    retry_preference = single_seam and retry_incomplete_seam_preference()
    process_id = ("auto_scaffold_corner_v7" if bounded_ends else "auto_scaffold_corner_v6" if centered else
                  "auto_scaffold_corner_v5" if retry_preference else
                  "auto_scaffold_corner_v4" if single_seam else
                  "auto_scaffold_corner_v3" if distributed else
                  "auto_scaffold_corner_v2" if optimized else "auto_scaffold_join")
    from backend.core.scaffold_connections import enabled, protect_miter_ports, route_join_tracks, scaffold_connections
    from backend.core.scaffold_connections import route_closed_tracks
    reconnect = route_closed_tracks() and seams
    from backend.core.scaffold_connections import route_revolute_tracks
    from backend.core.revolute_scaffold import joined_boundaries
    wraps = joined_boundaries(design, scaffold_connections(design)) if route_revolute_tracks() else set()
    if wraps:
        process_id = "auto_scaffold_connections_v5"
    elif reconnect:
        process_id = "auto_scaffold_connections_v4"
    elif route_join_tracks():
        process_id = "auto_scaffold_connections_v3"
    elif enabled():
        process_id = "auto_scaffold_connections_v2" if protect_miter_ports() else "auto_scaffold_connections_v1"
    bond_label = "authored connection" if enabled() else "Corner" if corner_routing_links(design) else "Join"
    scaffolds = [s for s in design.scaffolds() if not s.is_reference]
    originals = {
        slot(d.helix_id, bp, d.direction): d
        for s in scaffolds
        for d in s.domains
        for bp in domain_bp_range(d)
    }
    fixed = {
        forced_edge(fl)
        for fl in design.forced_ligations
        if forced_edge(fl)[0] in originals
    }
    if not _has_connections(design) and not any(a[0].startswith("join_") or b[0].startswith("join_") for a, b in fixed):
        return None
    if any(a not in originals or b not in originals for a, b in fixed):
        raise RoutingIntegrityError("An authored bond is missing its scaffold attachment.")
    if enabled():
        fixed = scaffold_connections(design) | wraps
        if any(a not in originals or b not in originals for a, b in fixed):
            raise RoutingIntegrityError("An authored connection is missing its scaffold attachment.")
    # Two disjoint scaffold spans can share a single crossbar helix ID.
    # Their miter bonds lead to different stem tracks.
    from backend.core.corner_scaffold_policy import scaffold_arm
    right_starts = {h.id: h.phase_miter_right.scaffold_join[int(h.direction == Direction.FORWARD)]
                    for h in design.helices if h.phase_miter_right}
    minimum_seams = minimum_seamed_crossovers(originals, fixed, right_starts) if distributed else 2
    preference_satisfied = True
    # A completed v3 route can have a necessary second exchange. Reusing
    # that route also avoids treating its extensions as new input material.
    if retry_preference and seams and not route_join_tracks() and not wraps:
        tracks = continuous_scaffold_tracks(originals, sorted(fixed), right_starts)
        incidence = defaultdict(int)
        for xo in interior_scaffold_crossovers(design):
            for half in (xo.half_a, xo.half_b):
                site = (half.helix_id, half.index, half.strand.value)
                incidence[tracks[scaffold_arm(site, right_starts)]] += 1
        preference_satisfied = all(count <= 2 for count in incidence.values())
    if (
        len(scaffolds) == 1
        and preference_satisfied
        and not scaffolds[0].routing_seed
        and any(xo.process_id == process_id for xo in design.crossovers)
        and (not distributed or not seams or len(interior_scaffold_crossovers(design)) >= minimum_seams)
        and (seams or not scaffold_seam_positions(design))
        and (not optimized or not unpaired_interior_crossovers(design))
        and not junction_errors(design)
        and not scaffold_routing_invariants(design, require_seams=seams)
    ):
        return design, result_type(
            warnings=[
                "Existing joined scaffold route is complete; all authored bonds retained."
            ]
        )
    honeycomb = design.lattice_type == LatticeType.HONEYCOMB
    period = HC_CROSSOVER_PERIOD if honeycomb else SQ_CROSSOVER_PERIOD
    bow = _HC_SCAF_BOW_RIGHT if honeycomb else _SQ_SCAF_BOW_RIGHT
    staples = _staple_coverage(design)
    helices = {h.id: h for h in design.helices}
    owner = {}
    for c in sorted(
        design.cluster_transforms, key=lambda c: (-len(c.helix_ids), not c.is_default)
    ):
        for hid in c.helix_ids:
            owner[hid] = c.id
    ranges = defaultdict(list)
    for key in originals:
        ranges[key[0], key[2]].append(key[1])
    protected_ends = corner_endpoints(design)
    if enabled():
        for a, b in fixed:
            for hid, bp, _ in (a, b):
                protected_ends.setdefault(hid, set()).add(bp)
    blocked = defaultdict(set)
    buffer_distance = {}
    if protect_miter_ports():
        from backend.core.phase_miter_ports import port_intervals
        margin = 14 if honeycomb else 16
        seam_edges = {forced_edge(link) for link in corner_routing_links(design)}
        for h in design.helices:
            blocked[h.id].update(m.bp_index for m in h.loop_skips)
        # Extend the exclusion from the duplex anchor, including the unpaired tail.
        for pair in fixed:
            for hid, bp, _ in pair:
                h = helices[hid]
                if h.phase_miter and h.phase_miter.scaffold_join:
                    for lo, hi in port_intervals(h):
                        if reconnect:
                            from backend.core.corner_scaffold_policy import CORNER_CROSSOVER_CLEARANCE_BP
                            for pos in range(lo - margin, hi + margin + 1):
                                distance = max(lo - pos, pos - hi, 0)
                                if distance <= CORNER_CROSSOVER_CLEARANCE_BP:
                                    blocked[hid].add(pos)
                                else:
                                    key = (hid, pos)
                                    buffer_distance[key] = min(distance, buffer_distance.get(key, margin))
                        else:
                            blocked[hid].update(range(lo - margin, hi + margin + 1))
                    continue
                elif pair in seam_edges:
                    lo = hi = bp
                else:
                    continue
                blocked[hid].update(range(lo - margin, hi + margin + 1))
    returns = {}
    prescribed = [xo for xo in design.crossovers if xo.process_id == "phase_join_return"] if protect_miter_ports() else []
    if prescribed:
        # Keep the contacting through tracks continuous near the staple cuts.
        core = {half.helix_id for xo in prescribed for half in (xo.half_a, xo.half_b)}
        for link in design.forced_ligations:
            if not link.phase_join_steps:
                continue
            for hid, bp, _ in forced_edge(link):
                if hid not in core:
                    blocked[hid].update(range(bp - margin, bp + margin + 1))
    nodes = dict(originals)
    # At most one local crossover period of end extension. Disconnected sections
    # and authored connector helices are never filled or extended.
    for (hid, direction), bps in ranges.items():
        if helices[hid].grid_pos is None:
            continue
        lo, hi = min(bps), max(bps)
        low_extension = [] if lo in protected_ends.get(hid, ()) else range(lo - period - 3, lo)
        high_extension = [] if hi in protected_ends.get(hid, ()) else range(hi + 1, hi + period + 4)
        for bp in [*low_extension, *high_extension]:
            nodes[hid, bp, direction] = Domain(
                helix_id=hid, start_bp=bp, end_bp=bp, direction=direction
            )
    edges, costs, junctions, edge_index = [], [], {}, {}
    outgoing, incoming = defaultdict(list), defaultdict(list)
    fixed_out = {a: b for a, b in fixed}
    fixed_in = {b: a for a, b in fixed}

    if len(fixed_out) != len(fixed) or len(fixed_in) != len(fixed):
        raise RoutingIntegrityError(
            "Conflicting authored scaffold bonds cannot be routed."
        )

    def edge(a, b, cost=0, xo=None):
        if (
            a not in nodes
            or b not in nodes
            or fixed_out.get(a, b) != b
            or fixed_in.get(b, a) != a
        ):
            return None
        if (a, b) in edge_index:
            return edge_index[a, b]
        i = len(edges)
        edge_index[a, b] = i
        edges.append((a, b))
        costs.append(cost + (a not in originals) + (b not in originals))
        outgoing[a].append(i)
        incoming[b].append(i)
        if xo is not None:
            junctions[i] = xo
        return i

    for a in nodes:
        edge(a, (a[0], a[1] + (1 if a[2] == "FORWARD" else -1), a[2]))
    helix_order = {h.id: i for i, h in enumerate(design.helices)}
    ordered_fixed = (sorted(fixed, key=lambda pair: tuple(
        (helix_order[key[0]], key[1], key[2]) for key in pair))
        if distributed else sorted(fixed))
    fixed_indices = [edge(a, b) for a, b in ordered_fixed]
    pairs = {}
    buffered = {}
    grid = defaultdict(list)
    for hid, direction in ranges:
        h = helices[hid]
        if h.grid_pos is not None:
            grid[owner.get(hid), h.lattice_frame_id, tuple(h.grid_pos)].append(
                (hid, direction)
            )
    for a in nodes:
        h = helices[a[0]]
        if h.grid_pos is None or _nick_bp(a[1], Direction(a[2]), period, bow) != a[1]:
            continue
        nb = _scaf_nb(design, *h.grid_pos, a[1])
        for hid, direction in grid.get((owner.get(h.id), h.lattice_frame_id, nb), []):
            b = (hid, a[1], direction)
            if direction == a[2] or not crossover_allowed(design, a[0], b[0], a[1]):
                continue
            if a[1] in blocked[a[0]] or b[1] in blocked[b[0]]:
                continue
            if not all(crossover_clear(protected_ends, k[0], k[1]) for k in (a, b)):
                continue
            clear = all(
                _staple_clearance(k[1], staples.get(k[0], [])) >= 3 for k in (a, b)
            )
            if optimized and any(
                min(ranges[k[0], k[2]]) < k[1] < max(ranges[k[0], k[2]])
                for k in (a, b) if (k[0], k[2]) in ranges
            ):
                clear = False
            if not clear and not seams:
                continue
            xo = crossover(
                half_a=HalfCrossover(helix_id=a[0], index=a[1], strand=a[2]),
                half_b=HalfCrossover(helix_id=b[0], index=b[1], strand=b[2]),
                process_id=process_id,
            )
            if buffer_distance:
                distance = min(buffer_distance.get((k[0], k[1]), margin + 1) for k in (a, b))
                if distance <= margin:
                    if (not clear and a in originals and b in originals
                            and a not in fixed_out and b not in fixed_in):
                        buffered[a[0], b[0], a[1]] = (a, b, xo, distance)
                    continue
            i = edge(a, b, 10, xo)
            if i is not None:
                pairs[a[0], b[0], a[1]] = (i, clear)
    if buffered:
        from backend.core.scaffold_ring_seams import connecting_seams
        for a, b, xo in connecting_seams(originals, edges, junctions, pairs, buffered, period, bow):
            i = edge(a, b, 10, xo)
            pairs[a[0], b[0], a[1]] = (i, False)
    rows, lower, upper = [], [], []

    def constraint(coeff, lo, hi):
        rows.append(coeff)
        lower.append(lo)
        upper.append(hi)

    # Choose a buried nick on an ordinary backbone bond away from fixed anchors.
    nick = next(
        (
            (a, b)
            for a, b in edges
            if a in originals
            and b in originals
            and a[0] == b[0]
            and helices[a[0]].grid_pos is not None
            and a not in fixed_out
            and b not in fixed_in
            and a[1] == (min(ranges[a[0], a[2]]) + max(ranges[a[0], a[2]])) // 2
        ),
        None,
    )
    if nick is None:
        raise RoutingIntegrityError(
            "No ordinary scaffold bond is available for a routing nick."
        )
    tail, head = nick
    if optimized:
        # Neither scaffold terminus may coincide with a crossover attachment.
        for i in junctions:
            if head in edges[i] or tail in edges[i]:
                constraint({i: 1}, 0, 0)
    for node in nodes:
        ins, outs = incoming[node], outgoing[node]
        if node in originals:
            constraint(dict.fromkeys(ins, 1), int(node != head), int(node != head))
            constraint(dict.fromkeys(outs, 1), int(node != tail), int(node != tail))
        else:
            constraint({**dict.fromkeys(ins, 1), **dict.fromkeys(outs, -1)}, 0, 0)
            constraint(dict.fromkeys(ins, 1), 0, 1)
    for i in fixed_indices:
        constraint({i: 1}, 1, 1)
    for xo in prescribed:
        a, b = xo.half_a, xo.half_b
        found = pairs.get((a.helix_id, b.helix_id, a.index))
        if not found or not found[1]:
            raise RoutingIntegrityError("An authored stem return is no longer a legal end turn.")
        i = found[0]
        junctions[i] = xo
        returns[a.helix_id] = i
        constraint({i: 1}, 1, 1)
    if bounded_ends:
        from backend.core.scaffold_end_turn_bounds import constrain_end_turns
        constrain_end_turns(edges, pairs, ranges, incoming, constraint)
    seam_indices = []
    for (a, b, bp), (i, clear) in pairs.items():
        if not seams or (optimized and clear):
            # End turns remain single crossovers. Reciprocal pairs belong in
            # the interior; seamless mode excludes them everywhere.
            for adjacent in (bp - 1, bp + 1):
                partner = pairs.get((b, a, adjacent))
                if partner is not None and (not seams or partner[1]):
                    constraint({i: 1, partner[0]: 1}, 0, 1)
        if clear:
            continue
        partner_bp = bp + (-1 if bp % period in bow else 1)
        partner = pairs.get((b, a, partner_bp))
        if partner is None:
            constraint({i: 1}, 0, 0)
        else:
            constraint({i: 1, partner[0]: -1}, 0, 0)
            seam_indices.append(i)
    if wraps:
        from backend.core.revolute_track_router import contract, route
        contracted = contract(originals, edges, junctions)
        track = contracted[0]
        minimum_seams = max(2, len({track[n] for n in originals}) - 2)
    if seams:
        constraint(dict.fromkeys(seam_indices, 1), minimum_seams, np.inf)
        if distributed:
            # Every continuous mandatory path contributes two outer ends.
            # Reciprocal seams exchange continuations but do not cap those ends;
            # each single end turn caps two, independent of the seam locations.
            terminals = sum(
                (a not in fixed_out and (a[0], a[1] + (1 if a[2] == "FORWARD" else -1), a[2]) not in originals)
                + (a not in fixed_in and (a[0], a[1] - (1 if a[2] == "FORWARD" else -1), a[2]) not in originals)
                for a in originals
            )
            end_indices = {i: 1 for i, clear in pairs.values() if clear}
            constraint(end_indices, terminals / 2, np.inf)
    seam_cap_rows = []
    seam_cap_relaxed = False
    if single_seam and seams:
        tracks = continuous_scaffold_tracks(originals, ordered_fixed, right_starts)
        incident = defaultdict(dict)
        for i in seam_indices:
            for a in edges[i]:
                key = track[a] if wraps else tracks[scaffold_arm(a, right_starts)]
                incident[key][i] = incident[key].get(i, 0) + 1
        for coefficients in incident.values():
            seam_cap_rows.append(len(rows))
            constraint(coefficients, 0, 2)
    retained_ids, retained = _isolated_circles(
        scaffolds, edges, junctions, pairs, set(seam_indices), head)
    if wraps and retained:
        raise RoutingIntegrityError("Joined Revolute has a closed track without a legal connecting seam.")
    if retained:
        # Fix each preserved molecule in its original traversal, including
        # the last-to-first bond. Its nucleotides still have degree one.
        for s in scaffolds:
            if s.id not in retained_ids:
                continue
            path = [slot(d.helix_id, bp, d.direction)
                    for d in s.domains for bp in domain_bp_range(d)]
            for a, b in zip(path, path[1:] + path[:1]):
                if (a, b) not in edge_index:
                    raise RoutingIntegrityError("A closed scaffold has an unavailable routing bond.")
                constraint({edge_index[a, b]: 1}, 1, 1)
        scaffolds = [s for s in scaffolds if s.id not in retained_ids]
    direct = None
    count_proven = True
    if wraps:
        direct = route(contracted, originals, edges, pairs, fixed_indices, head, tail,
                       seam_indices, rows, lower, upper, seam_cap_rows, ranges, period, bow, minimum_seams)
        if direct is not None:
            selected, path, seam_cap_relaxed = direct
            visited = set(path)
            count_proven = len(selected.intersection(seam_indices)) == minimum_seams + minimum_seams % 2
    elif protect_miter_ports() and not honeycomb and distributed:
        from backend.core.phase_miter_scaffold import rectangular_route
        direct = rectangular_route(helices, originals, edges, pairs, fixed_indices, head, tail, seams,
                                   seam_indices, rows, lower, upper)
        if returns and seams:
            from backend.core.phase_join_scaffold import residual_route
            direct = residual_route(design, originals, edges, pairs, fixed_indices, head, tail,
                                    seam_indices, rows, lower, upper, returns, right_starts)
        if direct is not None:
            selected, path = direct
            visited = set(path)
    if honeycomb and seams and single_seam and route_join_tracks() and right_starts:
        from backend.core.phase_join_track_router import track_route
        direct = track_route(originals, edges, pairs, fixed_indices, head, tail, seam_indices, rows,
                             lower, upper, returns, right_starts, tracks, minimum_seams, seam_cap_rows)
        if direct is not None:
            selected, path, seam_cap_relaxed = direct
            visited = set(path)
            # The splice can use one more pair than the theoretical minimum.
            count_proven = len(selected.intersection(seam_indices)) == minimum_seams + minimum_seams % 2
    variable_count = len(edges)
    flow_bound = 0
    if optimized and direct is None:
        from backend.core.scaffold_connectivity import add_connectivity
        variable_count, flow_bound = add_connectivity(
            nodes, ([node for node in originals if node not in retained] if retained else originals), edges, incoming, outgoing, head, tail, constraint,
            all_required=distributed)
    extension_costs = [cost - (10 if i in junctions else 0)
                       for i, cost in enumerate(costs)]
    # Lexicographic stages: reduce crossover count first, then shorten end
    # extensions without adding crossovers. Work limits are deterministic for
    # independent history replay; larger graphs get fewer branch-and-bound nodes.
    count_phase = optimized
    connected_incumbent = None
    extension_refined = True
    objective = np.array(([int(i in junctions) for i in range(len(edges))]
                          if optimized else costs) +
                         [0] * (variable_count - len(edges)), dtype=float)
    integrality = np.r_[np.ones(len(edges)), np.zeros(variable_count - len(edges))]
    bounds = Bounds(np.zeros(variable_count),
                    np.r_[np.ones(len(edges)), np.full(variable_count - len(edges), flow_bound)])
    deadline = time.monotonic() + 30
    while direct is None:
        rr, cc, vv = [], [], []
        for r, row in enumerate(rows):
            for c, v in row.items():
                rr.append(r)
                cc.append(c)
                vv.append(v)
        matrix = coo_matrix((vv, (rr, cc)), shape=(len(rows), variable_count)).tocsc()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RoutingIntegrityError(
                f"No complete route preserving every {bond_label} bond was found within 30 seconds."
            )
        from backend.core.routing_solve_cache import solve
        solution = solve(milp,
            objective,
            integrality=integrality,
            bounds=bounds,
            constraints=LinearConstraint(matrix, lower, upper),
            options={"time_limit": remaining, "mip_rel_gap": (0 if count_phase else 0.05) if optimized else 0.5,
                     **({"node_limit": (64 if len(nodes) < 2000 else 4)} if optimized else {})},
        )
        if seam_cap_rows and not seam_cap_relaxed and getattr(solution, "status", None) == 2:
            # Relax only after infeasibility is proved, never because a bounded
            # search failed to find an incumbent. Coverage and pairing stay hard.
            for row in seam_cap_rows:
                upper[row] = np.inf
            seam_cap_relaxed = True
            continue
        # Deterministic node limits may return an incumbent. Wall-clock limits
        # are failures: accepting their incumbents would make replay load-dependent.
        bounded = optimized and any(
            reason in getattr(solution, "message", "").lower()
            for reason in ("iteration limit", "solution limit")
        )
        if single_seam and seams and count_phase and bounded and solution.x is None:
            raise _SeamPreferenceSearchBound('Preferred seam search reached its work limit.')
        if connected_incumbent is not None and bounded and solution.x is None:
            solution = connected_incumbent
            extension_refined = False
        if solution.x is None:
            from backend.core.scaffold_route_failures import routing_failure
            raise RoutingIntegrityError(routing_failure(
                solution, bond_label=bond_label, seams=seams, design=design,
                edges=edges, junctions=junctions, originals=originals,
            ))
        if optimized and solution.status != 0 and not bounded:
            raise RoutingIntegrityError(
                f"Corner routing optimization stopped: {solution.message}; design unchanged."
            )
        if connected_incumbent is not None and (
            np.dot(extension_costs, connected_incumbent.x[:len(edges)]) <
            np.dot(extension_costs, solution.x[:len(edges)])
        ):
            solution = connected_incumbent
            extension_refined = False
        selected = {i for i, value in enumerate(solution.x[:len(edges)]) if value > 0.5}
        successor = {edges[i][0]: edges[i][1] for i in selected}
        path, visited, node = [], set(), head
        while node is not None and node not in visited:
            path.append(node)
            visited.add(node)
            node = successor.get(node)
        if node is not None or path[-1] != tail:
            raise RoutingIntegrityError(
                "Joined scaffold routing produced an invalid open path."
            )
        unseen = set(successor) - visited - retained
        if distributed and connected_incumbent is not None and unseen:
            # Refinement is optional: do not chase equivalent detached cycles
            # after a complete route satisfying the seam minimum already exists.
            selected = {i for i, value in enumerate(connected_incumbent.x[:len(edges)]) if value > 0.5}
            successor = {edges[i][0]: edges[i][1] for i in selected}
            path, visited, node = [], set(), head
            while node is not None and node not in visited:
                path.append(node)
                visited.add(node)
                node = successor.get(node)
            unseen = set(successor) - visited - retained
            extension_refined = False
        if not unseen:
            if count_phase:
                connected_incumbent = solution
                count_proven = solution.status == 0
                count_phase = False
                if distributed and len(nodes) >= 2000:
                    # Large routes retain their complete primary solution;
                    # extension refinement must not delay or invalidate it.
                    extension_refined = False
                    break
                crossover_count = len(selected & junctions.keys())
                constraint(dict.fromkeys(junctions, 1), crossover_count, crossover_count)
                objective = np.array(extension_costs +
                                     [0] * (variable_count - len(edges)), dtype=float)
                continue
            break
        while unseen:
            cycle, node = set(), min(unseen)
            while node not in cycle:
                cycle.add(node)
                node = successor[node]
            unseen -= cycle
            # Mandatory-base cycles must connect to the route. Optional-only cycles
            # may instead disappear in the next solve.
            if cycle & originals.keys():
                constraint(
                    {
                        i: 1
                        for a in cycle
                        for i in outgoing[a]
                        if edges[i][1] not in cycle
                    },
                    1,
                    np.inf,
                )
            else:
                constraint(
                    {i: 1 for i in selected if edges[i][0] in cycle}, 0, len(cycle) - 1
                )
    if not originals.keys() <= visited | retained:
        raise RoutingIntegrityError(
            "Joined routing omitted original scaffold nucleotides."
        )
    if retained:
        # These cycles are copied unchanged below. Seam centering and
        # route statistics apply to the new connected path only.
        selected = {i for i in selected if edges[i][0] not in retained}
    if centered and seams:
        from backend.core.scaffold_seam_centering import center_seams
        selected, path = center_seams(edges, selected, seam_indices, head, tail)
    domains, locations = [], {}
    for key in path:
        dm = nodes[key]
        previous = domains[-1] if domains else None
        if (
            previous
            and previous.helix_id == key[0]
            and previous.direction.value == key[2]
            and previous.overhang_id == dm.overhang_id
            and previous.binds_overhang_id == dm.binds_overhang_id
            and previous.end_bp + (1 if key[2] == "FORWARD" else -1) == key[1]
        ):
            previous.end_bp = key[1]
        else:
            domains.append(
                dm.model_copy(update={"start_bp": key[1], "end_bp": key[1]}, deep=True)
            )
        locations[key] = len(domains) - 1
    strand = scaffolds[0].model_copy(
        update={
            "domains": domains,
            "routing_seed": [],
            "circular": False,
            "sequence": None,
            "custom_scaffold_length": None,
        },
        deep=True,
    )
    marks = []
    strands_by_id = {s.id: s for s in scaffolds}
    for mark in design.flexible_segment_marks:
        if mark.strand_id in strands_by_id:
            dm = strands_by_id[mark.strand_id].domains[mark.domain_index]
            mark = mark.model_copy(
                update={
                    "strand_id": strand.id,
                    "domain_index": locations[
                        slot(dm.helix_id, mark.bp_index, dm.direction)
                    ],
                }
            )
        marks.append(mark)
    extents = defaultdict(list)
    for hid, bp, _ in path:
        extents[hid].append(bp)
    out = design.copy_with(
        strands=[s for s in design.strands if not s.is_scaffold or s.is_reference]
        + [strand] + [s for s in design.strands if s.id in retained_ids],
        helices=[
            _set_helix_extent(
                h,
                min(h.bp_start, min(extents[h.id])),
                max(h.bp_start + h.length_bp - 1, max(extents[h.id])),
            )
            if h.id in extents
            else h
            for h in design.helices
        ],
        crossovers=[
            xo
            for xo in design.crossovers
            if slot(xo.half_a.helix_id, xo.half_a.index, xo.half_a.strand)
            not in originals or slot(xo.half_a.helix_id, xo.half_a.index, xo.half_a.strand) in retained
        ]
        + [junctions[i] for i in sorted(selected) if i in junctions],
        flexible_segment_marks=marks,
    )
    out.flexible_connections = derive_flexible_connections(out)
    errors = junction_errors(out) + scaffold_routing_invariants(
        out, require_seams=seams
    )
    if distributed and seams and len(interior_scaffold_crossovers(out)) < minimum_seams:
        errors.append(f"Seamed routing requires at least {minimum_seams} interior crossovers.")
    if optimized and unpaired_interior_crossovers(out):
        errors.append("Interior scaffold crossovers must form neighboring reciprocal pairs.")
    if single_seam and seams and not seam_cap_relaxed:
        incidence = defaultdict(int)
        for xo in interior_scaffold_crossovers(out):
            for half in (xo.half_a, xo.half_b):
                site = (half.helix_id, half.index, half.strand.value)
                incidence[track[site] if wraps else tracks[scaffold_arm(site, right_starts)]] += 1
        if any(count > 2 for count in incidence.values()):
            errors.append("Preferred route exceeds two interior crossovers per continuous helix.")
    if errors:
        raise RoutingIntegrityError("; ".join(errors[:3]))
    result = result_type(
        warnings=[
            f"Routed one scaffold preserving all {len(fixed)} authored connections."
        ]
    )
    if retained_ids:
        result.warnings.append(
            f"Kept {len(retained_ids)} closed scaffold(s). No connection to the main route was found under the current routing constraints.")
    if optimized and not extension_refined:
        result.warnings.append("Extension refinement reached its search bound; retained the connected crossover-count solution.")
    if optimized and not count_proven:
        result.warnings.append("Connected paired-seam route found within the search bound; minimum crossover count is not proven.")
    if wraps:
        result.warnings[0] = (f"Routed one scaffold preserving {len(fixed - wraps)} authored connections "
                              f"and closing {len(wraps)} Revolute tracks at the fitted radius.")
    if wraps and seam_cap_relaxed:
        result.warnings.append("Used additional reciprocal seams on some tracks to connect the fitted ring.")
    elif seam_cap_relaxed:
        result.warnings.append("No complete route with at most two interior crossovers per continuous helix exists in the candidate graph; allowed additional paired seams to preserve full coverage.")
    if hasattr(result, "seam_xovers"):
        result.seam_xovers = sum(i in selected for i in seam_indices)
        for i in selected & junctions.keys():
            if i in seam_indices:
                continue
            a, b = edges[i]
            if a[1] < min(ranges[a[0], a[2]]):
                result.near_end_xovers += 1
            else:
                result.far_end_xovers += 1
    if hasattr(result, "end_xovers"):
        result.end_xovers = len(selected & junctions.keys())
    return out, result


def route_joined_scaffold(design, result_type, runner, *, seams=True):
    """Route joined components atomically; unrelated components use the normal router."""
    from backend.core.crossover_positions import crossover_neighbor
    from backend.core.constants import HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD
    from backend.core.models import LatticeType

    from backend.core.scaffold_connections import route_revolute_tracks
    if not route_revolute_tracks() and not _has_connections(design) and not any(
        fl.three_prime_helix_id.startswith("join_")
        or fl.five_prime_helix_id.startswith("join_")
        for fl in design.forced_ligations
    ):
        return None
    if any(c.domain_ids for c in design.cluster_transforms):
        raise RoutingIntegrityError(
            "Join routing currently requires whole-helix clusters; domain-level cluster membership was retained unchanged."
        )
    parent = {h.id: h.id for h in design.helices}

    def root(hid):
        while parent[hid] != hid:
            parent[hid] = parent[parent[hid]]
            hid = parent[hid]
        return hid

    def union(a, b):
        if a in parent and b in parent:
            parent[root(a)] = root(b)

    # Existing strands and authored bonds must stay together. Lattice routing
    # can add edges only within the same rigid cluster and lattice frame.
    for s in design.strands:
        for a, b in zip(s.domains, s.domains[1:]):
            union(a.helix_id, b.helix_id)
    for fl in design.forced_ligations:
        union(fl.three_prime_helix_id, fl.five_prime_helix_id)
    owner = {}
    for c in sorted(
        design.cluster_transforms, key=lambda c: (-len(c.helix_ids), not c.is_default)
    ):
        owner.update(dict.fromkeys(c.helix_ids, c.id))
    grid = defaultdict(list)
    for h in design.helices:
        if h.grid_pos is not None:
            grid[owner.get(h.id), h.lattice_frame_id, tuple(h.grid_pos)].append(h.id)
    period = (
        HC_CROSSOVER_PERIOD
        if design.lattice_type == LatticeType.HONEYCOMB
        else SQ_CROSSOVER_PERIOD
    )
    for h in design.helices:
        if h.grid_pos is None:
            continue
        for bp in range(period):
            nb = crossover_neighbor(
                design.lattice_type, *h.grid_pos, bp, is_scaffold=True
            )
            for hid in grid.get((owner.get(h.id), h.lattice_frame_id, nb), []):
                union(h.id, hid)
    groups = defaultdict(set)
    for hid in parent:
        groups[root(hid)].add(hid)
    if len(groups) == 1:
        return _route_component(design, result_type, seams=seams)
    outputs, result = [], result_type()
    for ids in groups.values():
        strand_ids = {
            s.id for s in design.strands if s.domains and s.domains[0].helix_id in ids
        }
        sub = design.copy_with(
            helices=[h for h in design.helices if h.id in ids],
            strands=[s for s in design.strands if s.id in strand_ids],
            crossovers=[x for x in design.crossovers if x.half_a.helix_id in ids],
            forced_ligations=[
                fl for fl in design.forced_ligations if fl.three_prime_helix_id in ids
            ],
            flexible_segment_marks=[
                m for m in design.flexible_segment_marks if m.strand_id in strand_ids
            ],
        )
        if not any(not s.is_reference for s in sub.scaffolds()):
            outputs.append(sub)
            continue
        routed = _route_component(sub, result_type, seams=seams)
        out, info = routed if routed is not None else runner(sub)
        if not info.valid:
            raise RoutingIntegrityError("; ".join(info.errors))
        outputs.append(out)
        result.warnings.extend(info.warnings)
        for attr in (
            "seam_xovers",
            "near_end_xovers",
            "far_end_xovers",
            "end_xovers",
            "bridge_xovers",
        ):
            if hasattr(result, attr):
                setattr(result, attr, getattr(result, attr) + getattr(info, attr))
    from backend.core.flexible_segments import derive_flexible_connections

    out = design.copy_with(
        **{
            attr: [item for d in outputs for item in getattr(d, attr)]
            for attr in (
                "helices",
                "strands",
                "crossovers",
                "forced_ligations",
                "flexible_segment_marks",
            )
        }
    )
    out.flexible_connections = derive_flexible_connections(out)
    return out, result
