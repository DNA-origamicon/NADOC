"""Seamed routes through a fitted full turn and its attached clusters.

Contract the actual ordinary and mandatory steps, including return paths that
cross a helix more than once. Match free ends, then splice the resulting cycles
with reciprocal exchanges. Only original directed graph edges can be selected.
"""
from collections import defaultdict

from networkx import Graph, max_weight_matching
from networkx.utils import UnionFind
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import min_weight_full_bipartite_matching


def contract(originals, edges, junctions):
    groups = UnionFind()
    starts, ends = set(originals), set(originals)
    for i, (a, b) in enumerate(edges):
        if i not in junctions:
            groups.union(a, b)
            if a in originals and b in originals:
                ends.discard(a)
                starts.discard(b)
    # Use insertion order for reproducible decisions across hash seeds.
    numbering = {}
    track = {a: numbering.setdefault(groups[a], len(numbering)) for a in originals}
    for a, b in edges:
        for node in (a, b):
            if node not in track:
                track[node] = numbering.get(groups[node])
    return track, sorted(track[n] for n in ends), sorted(track[n] for n in starts)


def _match(turns, exits, entries):
    if not exits:
        return []
    # Pair compatible turns at both ends where possible. Each short cycle
    # contributes a distinct opportunity for a reciprocal seam.
    graph = Graph()
    for (s, t), (cost, _) in turns.items():
        if s < t and (t, s) in turns:
            graph.add_edge(s, t, weight=-cost - turns[t, s][0])
    matched = max_weight_matching(graph, maxcardinality=True)
    if 2 * len(matched) == len(exits):
        return [turns[p][1] for a, b in sorted(matched) for p in ((a, b), (b, a))]
    left = {t: i for i, t in enumerate(exits)}
    right = {t: i for i, t in enumerate(entries)}
    rows, cols, costs = [], [], []
    for (s, t), (cost, _) in turns.items():
        rows.append(left[s])
        cols.append(right[t])
        costs.append(cost + 1)
    graph = csr_matrix((costs, (rows, cols)), shape=(len(left), len(right)))
    try:
        a, b = min_weight_full_bipartite_matching(graph)
    except ValueError:
        return None
    return [turns[exits[i], entries[j]][1] for i, j in zip(a, b)]


def route(contracted, originals, edges, pairs, fixed_indices, head, tail, seam_indices,
          rows, lower, upper, cap_rows, ranges, period, bow, minimum):
    track, exits, entries = contracted
    if len(exits) != len(entries):
        return None
    bounds = {k: (min(v), max(v)) for k, v in ranges.items()}
    legal = set(seam_indices)
    turns, swaps = {}, {}
    for (src, dst, bp), (i, clear) in pairs.items():
        a, b = edges[i]
        s, t = track[a], track[b]
        if head in (a, b) or tail in (a, b):
            continue
        if clear:
            high = a[2] == 'FORWARD'
            distances = [(bp - bounds[h, d][high]) * (1 if high else -1) for h, _, d in (a, b)]
            if min(distances) < 0 or s not in exits or t not in entries:
                continue
            score = sum(distances), i
            if (s, t) not in turns or score < turns[s, t]:
                turns[s, t] = score
        elif i in legal and s != t:
            partner = pairs.get((dst, src, bp + (-1 if bp % period in bow else 1)))
            if not partner or partner[0] not in legal or partner[0] < i:
                continue
            j = partner[0]
            if any(v in (head, tail) or v not in originals for v in (a, b, *edges[j])):
                continue
            if (track[edges[j][0]], track[edges[j][1]]) != (t, s):
                continue
            swaps.setdefault(tuple(sorted((s, t))), (i, j))

    chosen = _match(turns, exits, entries)
    if chosen is None:
        return None
    groups = UnionFind(track[n] for n in originals)
    for i in chosen:
        groups.union(*(track[n] for n in edges[i]))
    incidence = defaultdict(int)
    candidates = list(swaps)
    while candidates:
        candidates = [(a, b) for a, b in candidates if groups[a] != groups[b]]
        if not candidates:
            break
        a, b = min(candidates, key=lambda p: (max(incidence[p[0]], incidence[p[1]]),
                                               incidence[p[0]] + incidence[p[1]], p))
        groups.union(a, b)
        incidence[a] += 1
        incidence[b] += 1
        chosen.extend(swaps[a, b])
    ordinary = {a: i for i, (a, b) in enumerate(edges)
                if a[0] == b[0] and abs(a[1] - b[1]) == 1}
    ordinary.update((edges[i][0], i) for i in fixed_indices)
    while True:
        ordinary.update((edges[i][0], i) for i in chosen)
        path, seen, selected = [], set(), set()
        node = head
        while node not in seen:
            seen.add(node)
            path.append(node)
            if node == tail or node not in ordinary:
                break
            i = ordinary[node]
            selected.add(i)
            node = edges[i][1]
        if (path[-1] != tail or not originals.keys() <= seen or not set(chosen) <= selected
                or not set(fixed_indices) <= selected):
            return None
        if len(chosen) - len(exits) >= minimum:
            break
        extra = _interleaved(path, edges, swaps, chosen, incidence)
        if not extra:
            return None
        for pair in extra:
            chosen.extend(swaps[pair])
            for t in pair:
                incidence[t] += 1
    relaxed = False
    preferences = set(cap_rows)
    for r, (row, lo, hi) in enumerate(zip(rows, lower, upper, strict=True)):
        if not lo <= sum(c for i, c in row.items() if i in selected) <= hi:
            if r not in preferences:
                return None
            relaxed = True
    return selected, path, relaxed

def _interleaved(path, edges, swaps, chosen, incidence):
    """A first swap detaches a cycle. An alternating second swap rejoins it."""
    rank = {node: k for k, node in enumerate(path)}
    occupied = {node for i in chosen for node in edges[i]}
    options = []
    for pair, indices in swaps.items():
        sites = {node for i in indices for node in edges[i]}
        if sites & occupied:
            continue
        lo, hi = sorted(rank[edges[i][0]] for i in indices)
        options.append((sum(incidence[t] for t in pair), pair, lo, hi, sites))
    options.sort()
    for _, pair, lo, hi, sites in options:
        for _, other, a, b, targets in options:
            if ((lo < a < hi) != (lo < b < hi)) and sites.isdisjoint(targets):
                return pair, other
