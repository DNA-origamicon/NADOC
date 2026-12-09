"""Frame-aware lattice components and additive cluster repair.

These helpers change membership only; existing poses and topology are untouched.
"""

from collections import defaultdict
import json
from uuid import NAMESPACE_URL, uuid5

from backend.core.constants import HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD
from backend.core.crossover_positions import crossover_neighbor
from backend.core.models import ClusterRigidTransform, Design, LatticeType


class ClusterComponentLimit(ValueError):
    """An explicitly bounded caller refused graph work before edge allocation."""


def lattice_cluster_graph(design: Design, *, max_work=None) -> dict[str, set[str]]:
    # The graph reads lattice cells/frames, reference membership, and connection
    # endpoint helices. Extra-base chemistry, sequence, colors and history do
    # not change these edges. Explicit bounded audits still charge actual work.
    if max_work is not None:
        return _lattice_cluster_graph(design, max_work=max_work)
    from backend.core.topology_check_cache import cached
    key = (design.lattice_type, frozenset(design.reference_helix_ids()),
           tuple((h.id, tuple(h.grid_pos) if h.grid_pos is not None else None,
                  h.lattice_frame_id, tuple(getattr(h.axis_start, a) for a in 'xyz'),
                  tuple(getattr(h.axis_end, a) for a in 'xyz')) for h in design.helices),
           frozenset(frozenset((x.half_a.helix_id, x.half_b.helix_id)) for x in design.crossovers),
           frozenset(frozenset((x.three_prime_helix_id, x.five_prime_helix_id)) for x in design.forced_ligations))
    graph = cached('lattice-graph', key, lambda: _lattice_cluster_graph(design))
    return {identity: set(neighbors) for identity, neighbors in graph.items()}


def _lattice_cluster_graph(design: Design, *, max_work=None) -> dict[str, set[str]]:
    """Canonical lattice edges, separated by frame and legacy axial direction.

    Keep every helix at a cell (continuations may share cells). Reference and
    virtual linker helices are not movable lattice bodies. Forced-ligation-only
    edges remain articulation boundaries, matching geometry autodetection.
    """
    work = 0

    def charge(count):
        nonlocal work
        work += count
        if max_work is not None and work > max_work:
            raise ClusterComponentLimit("Lattice component adjacency exceeds the bounded grouping allowance.")

    refs = design.reference_helix_ids()
    helices = [
        h
        for h in design.helices
        if h.grid_pos is not None
        and h.id not in refs
        and not h.id.startswith("__lnk__")
    ]
    cells = defaultdict(list)
    keys = {}
    for h in helices:
        if h.lattice_frame_id is not None:
            frame = ("frame", h.lattice_frame_id)
        else:
            delta = [getattr(h.axis_end, a) - getattr(h.axis_start, a) for a in "xyz"]
            length = sum(v * v for v in delta) ** 0.5
            direction = (
                tuple(round(v / length, 6) for v in delta) if length else (0, 0, 0)
            )
            # Parallel and antiparallel helices share the same cross-section.
            if next((v for v in direction if v), 0) < 0:
                direction = tuple(-v for v in direction)
            frame = ("legacy", direction)
        keys[h.id] = frame
        cells[(frame, *h.grid_pos)].append(h.id)
    graph = {h.id: set() for h in helices}
    canonical = {
        frozenset((x.half_a.helix_id, x.half_b.helix_id)) for x in design.crossovers
    }
    forced = {
        frozenset((x.three_prime_helix_id, x.five_prime_helix_id))
        for x in design.forced_ligations
    }
    period = (
        HC_CROSSOVER_PERIOD
        if design.lattice_type == LatticeType.HONEYCOMB
        else SQ_CROSSOVER_PERIOD
    )
    for h in helices:
        for scaffold in (False, True):
            for index in range(period):
                if max_work is not None:
                    charge(1)
                cell = crossover_neighbor(
                    design.lattice_type, *h.grid_pos, index, is_scaffold=scaffold
                )
                if cell is None:
                    continue
                neighbors = cells.get((keys[h.id], *cell), ())
                # Co-located continuations can make a small cell table dense.
                # Charge the complete bucket before allocating any new edges.
                if max_work is not None:
                    charge(len(neighbors))
                for other in neighbors:
                    pair = frozenset((h.id, other))
                    if other != h.id and (pair not in forced or pair in canonical):
                        graph[h.id].add(other)
                        graph[other].add(h.id)
    return graph


def lattice_components(graph: dict[str, set[str]], ids: set[str]) -> list[list[str]]:
    """Deterministic connected components, including isolated single helices."""
    unseen = set(ids) & graph.keys()
    result = []
    while unseen:
        seed = min(unseen)
        unseen.remove(seed)
        component, stack = [], [seed]
        while stack:
            node = stack.pop()
            component.append(node)
            neighbors = graph[node] & unseen
            unseen.difference_update(neighbors)
            stack.extend(sorted(neighbors))
        result.append(sorted(component))
    return result


def cluster_unassigned_components(
    design: Design, eligible: set[str] | None = None, *, identity_seed=None,
    max_graph_work=None,
) -> Design:
    """Append identity-pose clusters for unassigned lattice components.

    Explicit repair considers all eligible lattice helices. Authoring supplies
    only new helices, leaving intentional old orphans alone. IDs are stable for
    feature replay. Domain-only claims also count as existing membership.
    """
    claimed = {hid for c in design.cluster_transforms for hid in c.helix_ids}
    domains = {
        (s.id, i): d.helix_id for s in design.strands for i, d in enumerate(s.domains)
    }
    claimed.update(
        domains.get((r.strand_id, r.domain_index))
        for c in design.cluster_transforms
        for r in c.domain_ids
    )
    graph = lattice_cluster_graph(design, max_work=max_graph_work)
    candidates = graph.keys() - claimed
    if eligible is not None:
        candidates &= eligible
    groups = lattice_components(graph, candidates)
    if not groups:
        return design
    clusters = list(design.cluster_transforms)
    names = {c.name for c in clusters}
    for group in groups:
        number = 1
        while f"Cluster {number}" in names:
            number += 1
        name = f"Cluster {number}"
        names.add(name)
        key = json.dumps([str(identity_seed) if identity_seed else design.id, group])
        clusters.append(
            ClusterRigidTransform(
                id=str(uuid5(NAMESPACE_URL, "nadoc:lattice-component:" + key)),
                name=name,
                auto_created=True,
                is_default=False,
                helix_ids=group,
            )
        )
    return design.model_copy(update={"cluster_transforms": clusters})


def repair_removed_auto_cluster_membership(
    before: Design, after: Design, removed_ids: set[str]
) -> Design:
    """Keep surviving extrusions grouped when history removes their auto group.

    Only identity-pose automatically created groups can be reconstructed without
    changing placement; explicit groups and transformed groups keep dependencies.
    """
    eligible = {
        hid
        for c in before.cluster_transforms
        if c.id in removed_ids
        and c.auto_created
        and not c.domain_ids
        and c.parent_cluster_id is None
        and c.translation == [0.0, 0.0, 0.0]
        and c.rotation == [0.0, 0.0, 0.0, 1.0]
        for hid in c.helix_ids
        if hid not in removed_ids
    }
    return cluster_unassigned_components(after, eligible) if eligible else after
