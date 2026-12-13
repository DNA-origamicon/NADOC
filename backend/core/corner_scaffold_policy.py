"""Versioned recognition and local protection of authored Corner connections."""

from contextlib import contextmanager
from contextvars import ContextVar
import re

from backend.core.part_history_proof import command_rows

_version = ContextVar("corner_scaffold_routing", default=0)
_selected = ContextVar("corner_scaffold_connections", default=None)
CORNER_CROSSOVER_CLEARANCE_BP = 3


@contextmanager
def corner_routing_version(version, connection_ids=None):
    if type(version) is not int or version not in (0, 1, 2, 3, 4, 5, 6, 7):
        raise ValueError("Unsupported corner scaffold routing version")
    selection = _selected.set(None if connection_ids is None else frozenset(connection_ids))
    token = _version.set(version)
    try:
        yield
    finally:
        _version.reset(token)
        _selected.reset(selection)


def corner_routing_links(design):
    """Include zero-insert seams too; identity alone cannot certify ownership."""
    if _version.get() == 0:
        return ()
    selected = _selected.get()
    if selected is not None:
        links = tuple(link for link in design.forced_ligations if link.id in selected)
        return links
    return native_corner_links(design)


def native_corner_links(design, *, include_joins=True):
    """Resolve the public operation selection from its native construction history."""
    # Routing clusters count both the parent and its native child commands.
    # Recognition scans existing history; it must not truncate a valid long part.
    limit = sum(1 + len(getattr(entry, "children", [])) for entry in design.feature_log)
    operations = set()
    for _, kind, params in command_rows(design, limit):
        version = params.get("_proof_version")
        if type(version) is not int:
            continue
        if kind == "corner" and version in (1, 2, 3, 4):
            operations.add(params.get("operation_id"))
        elif (include_joins and kind == "cluster-join" and version == 1
              and params.get("method") in ("corner", "corner_t", "end_to_side")
              and "fixed_cluster_id" in params and params.get("mode") != "free"):
            # These joins author the same reciprocal Corner seams, including
            # zero-insert connections. Preserve their selected identities when
            # routing after Join; old histories retain their recorded selection.
            operations.add(params.get("bridge_identity_seed"))
    return tuple(
        link for link in design.forced_ligations
        if link.id.rpartition(":seam:")[0] in operations
        and re.fullmatch("[0-9a-f]{24}", link.id.rpartition(":seam:")[2])
    )


def corner_endpoints(design):
    endpoints = {}
    for link in corner_routing_links(design):
        for end in ("three_prime", "five_prime"):
            endpoints.setdefault(getattr(link, end + "_helix_id"), set()).add(
                getattr(link, end + "_bp"))
    return endpoints


def crossover_clear(endpoints, helix_id, bp):
    return all(abs(bp - endpoint) > CORNER_CROSSOVER_CLEARANCE_BP
               for endpoint in endpoints.get(helix_id, ()))


def optimized_corner_routing():
    return _version.get() >= 2


def interior_scaffold_crossovers(design):
    """Resolve interior scaffold transitions using actual strand directions."""
    from backend.core.sequences import domain_bp_range
    from backend.core.scaffold_invariants import _staple_coverage, _staple_clearance

    ranges = {}
    directions = set()
    for strand in design.scaffolds():
        if strand.is_reference:
            continue
        for domain in strand.domains:
            directions.add((domain.helix_id, domain.direction))
            bps = ranges.setdefault(domain.helix_id, [])
            bps.extend(domain_bp_range(domain))
    bounds = {hid: (min(bps), max(bps)) for hid, bps in ranges.items()}
    staples = _staple_coverage(design)
    crossovers = [xo for xo in design.crossovers
                  if (xo.half_a.helix_id, xo.half_a.strand) in directions]
    return [xo for xo in crossovers if any(
        bounds[h.helix_id][0] < h.index < bounds[h.helix_id][1]
        or _staple_clearance(h.index, staples.get(h.helix_id, [])) < 3
        for h in (xo.half_a, xo.half_b) if h.helix_id in bounds)]


def unpaired_interior_crossovers(design):
    """Every scaffold interior transition needs a reciprocal adjacent transition."""
    if _version.get() == 2:
        # Preserve the historical v2 guard when replaying saved operations.
        directions = {(d.helix_id, d.direction) for s in design.scaffolds()
                      if not s.is_reference for d in s.domains}
        transitions = {(x.half_a.helix_id, x.half_b.helix_id, x.half_a.index)
                       for x in design.crossovers
                       if (x.half_a.helix_id, x.half_a.strand) in directions}
        return [xo.id for xo in interior_scaffold_crossovers(design) if not any(
            (xo.half_b.helix_id, xo.half_a.helix_id, xo.half_a.index + delta) in transitions
            for delta in (-1, 1))]
    from backend.core.topology_integrity import half_slot, slot

    # Half A/B is storage order, not traversal order for manually authored
    # crossovers. Resolve direction from the actual scaffold domain junctions.
    realized = {(slot(a.helix_id, a.end_bp, a.direction),
                 slot(b.helix_id, b.start_bp, b.direction))
                for strand in design.scaffolds() if not strand.is_reference
                for a, b in zip(strand.domains, strand.domains[1:])}
    directed = {}
    for xo in design.crossovers:
        a, b = half_slot(xo.half_a), half_slot(xo.half_b)
        if (a, b) in realized:
            directed[xo.id] = (a, b)
        elif (b, a) in realized:
            directed[xo.id] = (b, a)
    transitions = {(a[0], b[0], a[1]) for a, b in directed.values()}
    invalid = []
    for xo in interior_scaffold_crossovers(design):
        edge = directed.get(xo.id)
        if edge is None or not any(
            (edge[1][0], edge[0][0], edge[0][1] + delta) in transitions
            for delta in (-1, 1)
        ):
            invalid.append(xo.id)
    return invalid


def distributed_corner_seams():
    return _version.get() >= 3


def prefer_single_helix_seam():
    return _version.get() >= 4


def retry_incomplete_seam_preference():
    return _version.get() >= 5


def prefer_centered_corner_seams():
    return _version.get() >= 6


def bound_corner_end_turns():
    return _version.get() >= 7


def continuous_scaffold_tracks(originals, fixed):
    """Map directed helix arms to continuous tracks across authored bonds."""
    parent = {(node[0], node[2]): (node[0], node[2]) for node in originals}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for a, b in fixed:
        left, right = (a[0], a[2]), (b[0], b[2])
        if left in parent and right in parent:
            parent[root(right)] = root(left)
    return {key: root(key) for key in parent}


def minimum_seamed_crossovers(originals, fixed):
    """n counts continuous directed helices, joining their authored corner arms.

    Count independently of current strand routing, cluster subdivisions and the
    number of Corner operations. Reciprocal pairing rounds odd lower bounds up.
    """
    parent = {(node[0], node[2]): (node[0], node[2]) for node in originals}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for a, b in fixed:
        left, right = (a[0], a[2]), (b[0], b[2])
        if left in parent and right in parent:
            parent[root(right)] = root(left)
    n = len({root(key) for key in parent})
    return max(2, n - 2)
