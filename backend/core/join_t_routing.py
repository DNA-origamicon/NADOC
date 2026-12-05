"""Local directed graph edits for the user-facing Corner-style T Join.

Only clipped material and explicitly selected attachment edges are changed.
Cycles are opened at an ordinary backbone edge inside the junction region.
"""

from backend.core.sequences import domain_bp_range
from backend.core.topology_integrity import forced_edge, half_slot


def route_t_join(design, keep, bridges, local_keys, seed):
    from backend.core.models import ForcedLigation
    from backend.core.flexible_segments import derive_flexible_connections
    from backend.core.topology_integrity import (
        domain_order_errors,
        occupancy_errors,
        junction_errors,
    )

    nodes, owner, successors, original_edges = {}, {}, {}, set()
    sources = {s.id: s for s in design.strands if not s.is_reference}
    for s in sources.values():
        previous = None
        for di, d in enumerate(s.domains):
            for bp in domain_bp_range(d):
                key = (d.helix_id, bp, d.direction.value)
                if key in nodes:
                    raise ValueError(
                        "T Join requires unambiguous nucleotide occupancy."
                    )
                nodes[key] = d.model_copy(update={"start_bp": bp, "end_bp": bp})
                owner[key] = (s.id, di)
                successors[key] = None
                if previous is not None:
                    successors[previous] = key
                    original_edges.add((previous, key))
                previous = key
    removed = {
        k
        for k in nodes
        if k[0] in keep and not any(lo <= k[1] <= hi for lo, hi in keep[k[0]])
    }
    for key in removed:
        del nodes[key]
        del successors[key]
    for key, target in successors.items():
        if target in removed:
            successors[key] = None
    used_a, used_b, new_edges = set(), set(), set()
    for bridge in bridges:
        a, b = (
            tuple(bridge[side][k] for k in ("helix_id", "bp_index", "direction"))
            for side in ("from", "to")
        )
        if a not in nodes or b not in nodes or a in used_a or b in used_b:
            raise ValueError("T Join reuses or removes an attachment nucleotide.")
        if sources[owner[a][0]].is_scaffold != sources[owner[b][0]].is_scaffold:
            raise ValueError(
                "The selected face register mixes scaffold and staple polarity. Reverse the stem orientation or choose another register."
            )
        used_a.add(a)
        used_b.add(b)
        for key in successors:
            if successors[key] == b:
                successors[key] = None
        successors[a] = b
        new_edges.add((a, b))
    # Every removed external edge must be local to the planned interface.
    live = {(a, b) for a, b in successors.items() if b is not None}
    lost = original_edges - live
    if any(a not in local_keys and b not in local_keys for a, b in lost):
        raise ValueError("T Join would change routing outside the junction region.")
    visited, paths, nicks = set(), [], []

    def walk(root):
        path = []
        while root is not None and root not in visited:
            visited.add(root)
            path.append(root)
            root = successors[root]
        paths.append(path)

    targets = {b for b in successors.values() if b is not None}
    for root in sorted(nodes.keys() - targets):
        walk(root)
    while len(visited) < len(nodes):
        root = min(nodes.keys() - visited)
        cycle, cursor = [], root
        while cursor not in cycle:
            cycle.append(cursor)
            cursor = successors[cursor]
        cuts = [
            a
            for a in cycle
            if a in local_keys
            and successors[a] in local_keys
            and a[0] == successors[a][0]
            and (a, successors[a]) in original_edges
            and (a, successors[a]) not in new_edges
        ]
        if not cuts:
            raise ValueError(
                "T Join creates a closed route without a local ordinary backbone available for a nick."
            )
        cut = min(cuts)
        root = successors[cut]
        nicks.append((cut, root))
        successors[cut] = None
        walk(root)
    live = {(a, b) for a, b in successors.items() if b is not None}
    lost = original_edges - live
    result = design.model_copy(deep=True)
    result.crossovers = [
        x
        for x in result.crossovers
        if not ({half_slot(x.half_a), half_slot(x.half_b)} & removed)
        and frozenset((half_slot(x.half_a), half_slot(x.half_b)))
        not in {frozenset(e) for e in lost}
    ]
    result.forced_ligations = [
        x
        for x in result.forced_ligations
        if not set(forced_edge(x)) & removed
        and frozenset(forced_edge(x)) not in {frozenset(e) for e in lost}
    ]
    for bridge in bridges:
        a, b = (bridge[side] for side in ("from", "to"))
        result.forced_ligations.append(
            ForcedLigation(
                id=bridge["id"],
                three_prime_helix_id=a["helix_id"],
                three_prime_bp=a["bp_index"],
                three_prime_direction=a["direction"],
                five_prime_helix_id=b["helix_id"],
                five_prime_bp=b["bp_index"],
                five_prime_direction=b["direction"],
                extra_bases="N" * bridge["extra_bases"] or None,
            )
        )
    routed, used = [], set()
    for index, path in enumerate(paths):
        sid = owner[path[0]][0]
        source = sources[sid]
        original_path = [
            (d.helix_id, bp, d.direction.value)
            for d in source.domains
            for bp in domain_bp_range(d)
        ]
        if path == original_path:
            routed.append(source.model_copy(deep=True))
            used.add(sid)
            continue
        strand = source.model_copy(deep=True)
        strand.id = f"{seed}:route:{index}"
        strand.sequence = None
        strand.custom_scaffold_length = None
        strand.routing_seed = []
        domains, last = [], None
        for key in path:
            dm = nodes[key]
            if (
                domains
                and owner[key] == last
                and domains[-1].helix_id == dm.helix_id
                and abs(domains[-1].end_bp - dm.start_bp) == 1
            ):
                domains[-1].end_bp = dm.end_bp
            else:
                domains.append(dm.model_copy(deep=True))
            last = owner[key]
        strand.domains = domains
        routed.append(strand)
    changed_ids = set(sources) - used
    if any(e.strand_id in changed_ids for e in result.extensions) or any(
        m.strand_id in changed_ids for m in result.flexible_segment_marks
    ):
        raise ValueError(
            "Remove terminal extensions or flexible annotations on strands affected by T Join."
        )
    result.strands = [s for s in result.strands if s.is_reference] + routed
    result.flexible_connections = derive_flexible_connections(result)
    errors = (
        domain_order_errors(result) + occupancy_errors(result) + junction_errors(result)
    )
    if errors:
        raise ValueError("T Join routing failed: " + "; ".join(errors[:3]))
    return result, dict(
        removed_nucleotides=len(removed),
        local_nicks=nicks,
        removed_edges=sorted(lost),
        added_edges=sorted(new_edges),
    )
