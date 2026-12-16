"""Recover closed scaffold tracks stranded by the preferred miter buffer."""


def connecting_seams(originals, edges, junctions, pairs, buffered, period, bow):
    """Offer reciprocal exchanges in order of decreasing port clearance.

    Use the authored backbone graph, independent of current nicks or manual
    crossover edits. Ordinary open tracks keep their full end-turn buffer.
    Only reconnect components with no open track. The normal routing solve
    still proves direction, degree, reciprocal pairing and full coverage.
    """
    parent = {key: key for key in originals}
    starts, ends = set(originals), set(originals)

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def connect(a, b):
        a, b = root(a), root(b)
        parent[b] = a

    for i, (a, b) in enumerate(edges):
        if i not in junctions and a in originals and b in originals:
            connect(a, b)
            starts.discard(b)
            ends.discard(a)

    def partner(key):
        a, b, bp = key
        return b, a, bp + (-1 if bp % period in bow else 1)

    # An exchange can straddle the preferred buffer by one base. Consider
    # both halves together, including an already admitted outside half.
    for key, (i, turn) in pairs.items():
        if not turn and partner(key) in pairs:
            a, b = edges[i]
            if a in originals and b in originals:
                connect(a, b)
    open_components = {root(k) for k in starts | ends}
    candidates = []
    for key, (a, b, xo, distance) in buffered.items():
        other = partner(key)
        if other in buffered:
            if key[2] > other[2]:
                continue
            distance = min(distance, buffered[other][3])
        elif other not in pairs or pairs[other][1]:
            continue
        candidates.append((key, other, distance))

    for key, other, _ in sorted(candidates, key=lambda item: -item[2]):
        a, b, *_ = buffered[key]
        left, right = root(a), root(b)
        if left == right or (left in open_components and right in open_components):
            continue
        if right in open_components:
            open_components.add(left)
        connect(left, right)
        yield buffered[key][:3]
        if other in buffered:
            yield buffered[other][:3]
