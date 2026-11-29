"""Compact single-commodity flow certificate for a connected scaffold path."""
from collections import defaultdict


def add_connectivity(nodes, originals, edges, incoming, outgoing, head, tail, constraint, *, all_required=False):
    # Collapse forced-through chains. Branch points and the routing nick remain
    # explicit; optional chains are allowed to carry flow only when selected.
    parent = {node: node for node in nodes}

    def root(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for a, b in edges:
        if a != tail and b != head and len(outgoing[a]) == len(incoming[b]) == 1:
            parent[root(b)] = root(a)
    groups = {node: root(node) for node in nodes}
    # One mandatory anchor per directed helix span gives a much tighter flow
    # capacity than one unit per nucleotide/branch. The caller still eliminates
    # detached cycles and verifies every original nucleotide on the final path.
    anchors = {}
    for node in originals:
        anchors.setdefault((node[0], node[2]), node)
    required = {groups[node] for node in anchors.values()} | {groups[tail]}
    if all_required:
        required = {groups[node] for node in originals}
    source = groups[head]
    demand = len(required - {source})
    balances = defaultdict(dict)
    count = len(edges)
    for i, (a, b) in enumerate(edges):
        a, b = groups[a], groups[b]
        if a == b:
            continue
        flow = count
        count += 1
        constraint({flow: 1, i: -demand}, -float('inf'), 0)
        balances[a][flow] = -1
        balances[b][flow] = 1
    for group in dict.fromkeys(groups.values()):
        needed = -demand if group == source else int(group in required)
        constraint(balances[group], needed, needed)
    return count, demand
