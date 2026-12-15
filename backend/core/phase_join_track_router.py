"""Seamed routing on the continuous tracks of a honeycomb Phase-Aware Join.

A track traverses the miter, including just one arm of a cut crossbar.
Choose turns and reciprocal exchanges on these tracks. Only a path passing
the original nucleotide constraints can replace the general solver.
"""

from collections import defaultdict

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from backend.core.corner_scaffold_policy import scaffold_arm


def _arcs(count, turns, swaps, positions):
    """Contract ordinary runs between switches, in actual backbone order.

    Nodes 0..count-1 are track exits. Each possible seam has two input
    nodes. Off, they continue along their respective tracks. On, they
    exchange successors. Each end turn goes from an exit to a track entry.
    """
    stations = [[] for _ in range(count)]
    for k, (a, b) in enumerate(swaps):
        for side, track in enumerate((a, b)):
            stations[track].append((positions[k, track], count + 2 * k + side))
    entries, following = [], {}
    for exit_node, sites in enumerate(stations):
        nodes = [node for _, node in sorted(sites)] + [exit_node]
        entries.append(nodes[0])
        following.update(zip(nodes, nodes[1:]))

    on = [[(a, entries[b])] for a, b in turns]
    off = [[] for _ in turns]
    for k in range(len(swaps)):
        x = count + 2 * k
        y = x + 1
        on.append([(x, following[y]), (y, following[x])])
        off.append([(x, following[x]), (y, following[y])])
    return on, off


def _cycles(on, off, selected):
    successor = {
        a: b for k in range(len(on)) for a, b in (on[k] if k in selected else off[k])
    }
    unseen = set(successor)
    while unseen:
        node = min(unseen)
        cycle = set()
        while node in unseen:
            unseen.remove(node)
            cycle.add(node)
            node = successor[node]
        yield cycle


def _cut(cycle, on, off):
    # At least one arc must leave this cycle. An unselected switch
    # contributes its straight arcs with coefficient (1 - x).
    def crosses(links):
        return sum(a in cycle and b not in cycle for a, b in links)

    row, lower = {}, 1
    for k, (active, inactive) in enumerate(zip(on, off, strict=True)):
        base = crosses(inactive)
        lower -= base
        delta = crosses(active) - base
        if delta:
            row[k] = delta
    return row, lower, np.inf


def _solve(costs, constraints):
    rr, cc, vv = [], [], []
    lower, upper = [], []
    for r, (row, lo, hi) in enumerate(constraints):
        rr.extend([r] * len(row))
        cc.extend(row)
        vv.extend(row.values())
        lower.append(lo)
        upper.append(hi)
    matrix = coo_matrix((vv, (rr, cc)), shape=(len(constraints), len(costs)))
    return milp(
        costs,
        integrality=1,
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"node_limit": 256, "mip_rel_gap": 0},
    )


def _circuit(count, turns, swaps, required, minimum, positions):
    on, off = _arcs(count, turns, swaps, positions)
    start = len(turns)
    incoming, outgoing, incident = (
        defaultdict(dict),
        defaultdict(dict),
        defaultdict(dict),
    )
    for k, (a, b) in enumerate(turns):
        outgoing[a][k] = incoming[b][k] = 1
    for k, (a, b) in enumerate(swaps, start):
        incident[a][k] = incident[b][k] = 1

    constraints = []
    for a in range(count):
        constraints.extend([(outgoing[a], 1, 1), (incoming[a], 1, 1)])
    for k, (_, i) in enumerate(turns.values()):
        if i in required:
            constraints.append(({k: 1}, 1, 1))
    constraints.append(
        (dict.fromkeys(range(start, len(on)), 1), (minimum + 1) // 2, np.inf)
    )
    # With one exchange per track, all legal sites for the same track
    # pair are equivalent. Only relax this preference after infeasibility.
    for a in range(count):
        constraints.append((incident[a], 0, 1))

    costs = [cost for cost, _ in turns.values()] + [1] * len(swaps)
    choices = [(i,) for _, i in turns.values()] + list(swaps.values())
    relaxed = False
    for iteration in range(80):
        result = _solve(costs, constraints)
        if result.status == 2 and not relaxed:
            relaxed = True
            # Prefer spreading the exchanges. A second pair on a track
            # costs more than one extra pair shared by unused tracks.
            for a in range(count):
                incident[a][len(costs)] = -1
                costs.append(2)
            continue
        if result.status != 0:
            return
        selected = set(np.flatnonzero(result.x[: len(on)] > 0.5))
        cycles = list(_cycles(on, off, selected))
        if len(cycles) == 1:
            break
        if relaxed and len(cycles) == 2 and iteration >= 10:
            # One more exchange between distinct cycles splices them.
            # Use only an admitted pair, and keep at most two per track.
            bridge = next(
                (
                    k
                    for k, (a, b) in enumerate(swaps, start)
                    if k not in selected
                    and sum(x in cycles[0] for x, _ in on[k]) == 1
                    and all(len(selected.intersection(incident[t])) < 2 for t in (a, b))
                ),
                None,
            )
            if bridge is not None:
                selected.add(bridge)
                break
        constraints.extend(_cut(c, on, off) for c in cycles)
    else:
        return
    return [i for k in sorted(selected) for i in choices[k]], relaxed


def track_route(
    originals,
    edges,
    pairs,
    fixed,
    head,
    tail,
    seam_indices,
    rows,
    lower,
    upper,
    returns,
    right_starts,
    tracks,
    minimum,
    seam_cap_rows,
):
    ids = {}

    def track(node):
        key = tracks[scaffold_arm(node, right_starts)]
        return ids.setdefault(key, len(ids))

    bounds = {}
    for node in originals:
        track(node)
        hid, bp, direction = node
        lo, hi = bounds.get((hid, direction), (bp, bp))
        bounds[hid, direction] = min(lo, bp), max(hi, bp)

    legal = set(seam_indices)
    required = set(returns.values())
    turns, swaps = {}, {}
    neighbors = set()
    for (src, dst, bp), (i, clear) in pairs.items():
        a, b = edges[i]
        if head in (a, b) or tail in (a, b):
            continue
        s, t = track(a), track(b)
        if clear:
            # Keep the shortest admitted extension for each directed turn.
            high = a[2] == "FORWARD"
            sign = 1 if high else -1
            da, db = (sign * (bp - bounds[h, d][high]) for h, _, d in (a, b))
            if min(da, db) < 0:
                continue
            if src in returns and i not in required:
                continue
            score = da + db, i
            if (s, t) not in turns or score < turns[s, t]:
                turns[s, t] = score
        elif i in legal and a[2] == "FORWARD" and s != t:
            other = pairs.get((dst, src, bp + 1))
            if not other or other[0] not in legal:
                continue
            j = other[0]
            key = tuple(sorted((s, t)))
            neighbors.add(key)
            if (
                head in edges[j]
                or tail in edges[j]
                or any(v not in originals for v in (a, b, *edges[j]))
            ):
                continue
            swaps.setdefault(key, (i, j))

    # The reduced graph must represent every possible neighbor before it
    # can establish infeasibility of the one-pair preference.
    if neighbors != swaps.keys() or not required <= {i for _, i in turns.values()}:
        return
    ordinary = {a: i for i, (a, b) in enumerate(edges) if a[0] == b[0]}
    successor = {
        a: edges[i][1]
        for a, i in ordinary.items()
        if edges[i][1] in originals and a in originals
    }
    successor.update(edges[i] for i in fixed)
    # Defer edited inputs with gaps or closed tracks to the full model.
    incoming = set(successor.values())
    starts = [node for node in originals if node not in incoming]
    if len(starts) != len(ids) or len({track(node) for node in starts}) != len(ids):
        return
    rank = {}
    for node in starts:
        while node is not None and node not in rank:
            rank[node] = len(rank)
            node = successor.get(node)
    if len(rank) != len(originals):
        return
    positions = {
        (k, track(edges[i][0])): rank[edges[i][0]]
        for k, pair in enumerate(swaps.values())
        for i in pair
    }
    found = _circuit(len(ids), turns, swaps, required, minimum, positions)
    if found is None:
        return
    joins, relaxed = found
    # Validate every original row except the explicitly relaxed preference.
    # Never change any of the general solver's bounds on a failed proposal.
    skipped = set(seam_cap_rows) if relaxed else set()
    next_edge = ordinary
    next_edge.update((edges[i][0], i) for i in [*fixed, *joins])
    node, path, seen, selected = head, [], set(), set()
    while node not in seen:
        seen.add(node)
        path.append(node)
        if node == tail or node not in next_edge:
            break
        i = next_edge[node]
        selected.add(i)
        node = edges[i][1]
    if node != tail or not originals.keys() <= seen or not set(joins) <= selected:
        return
    if all(
        lo <= sum(c for i, c in row.items() if i in selected) <= hi
        for r, (row, lo, hi) in enumerate(zip(rows, lower, upper, strict=True))
        if r not in skipped
    ):
        return selected, path, relaxed
