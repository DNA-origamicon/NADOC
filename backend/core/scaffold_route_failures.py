"""Explain failed routing without changing candidates or molecular placement."""


def seamless_obstruction(design, edges, junctions, originals):
    """Find a necessary end-cycle condition violated by the candidate graph.

    Contract ordinary backbone and authored bonds into continuous tracks. An
    end-only route must visit every required track in one directed cycle, opened
    at its buried nick. The graph deliberately includes all optional extensions:
    an obstruction in this superset also obstructs the constrained solve.
    Passing these necessary checks is not a proof of routability.
    """
    parent = {node: node for edge in edges for node in edge}

    def root(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for i, (a, b) in enumerate(edges):
        if i not in junctions:
            parent[root(b)] = root(a)
    required = {root(node) for node in originals if node in parent}
    outgoing = {node: set() for node in required}
    incoming = {node: set() for node in required}
    for i in junctions:
        a, b = (root(node) for node in edges[i])
        if a in required and b in required:
            outgoing[a].add(b)
            incoming[b].add(a)
    labels = {h.id: str(h.label) if h.label is not None and h.label != '' else str(i)
              for i, h in enumerate(design.helices)}

    def describe(tracks):
        ids = {node[0] for node in originals if node in parent and root(node) in tracks}
        return ', '.join(labels[h.id] for h in design.helices if h.id in ids)

    for node in sorted(required):
        if not incoming[node] or not outgoing[node]:
            return f'A continuous track through helices {describe({node})} has no compatible incoming or outgoing end turn.'
    forced = {(a, next(iter(bs))) for a, bs in outgoing.items() if len(bs) == 1}
    forced.update((next(iter(aa)), b) for b, aa in incoming.items() if len(aa) == 1)
    successors, predecessors = {}, {}
    for a, b in sorted(forced):
        if (a in successors and successors[a] != b) or (b in predecessors and predecessors[b] != a):
            return 'Required end turns compete for the same scaffold end.'
        successors[a] = b
        predecessors[b] = a
    for start in sorted(successors):
        path, indices, node = [], {}, start
        while node in successors and node not in indices:
            indices[node] = len(path)
            path.append(node)
            node = successors[node]
        if node in indices:
            cycle = set(path[indices[node]:])
            if len(cycle) < len(required):
                return (f'End turns force a separate scaffold loop through helices {describe(cycle)}; '
                        'it cannot reach the remaining tracks without an interior seam.')
    return None


def routing_failure(solution, *, bond_label, seams, design, edges, junctions, originals):
    prefix = f'No complete scaffold route preserving every {bond_label} bond was found.'
    if getattr(solution, 'status', None) == 2:
        if not seams:
            reason = seamless_obstruction(design, edges, junctions, originals)
            return (prefix + ' Seamless end-only routing is infeasible with the retained bonds '
                    'and current one-period end-extension bounds. ' +
                    ((reason + ' ') if reason else '') + 'Use Seamed or change the cross-section/Join arrangement.')
        return prefix + ' The available paired seams and end turns cannot satisfy all retained bonds and coverage constraints.'
    message = getattr(solution, 'message', '').lower()
    if any(word in message for word in ('limit', 'time')):
        return prefix + ' The routing search reached its work/time bound; this does not prove the design is impossible.'
    return prefix
