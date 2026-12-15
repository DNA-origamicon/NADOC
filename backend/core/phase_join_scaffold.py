"""Fast seamed scaffold routing on the directed graph of a residual T."""

from collections import defaultdict


def _path(mate, options):
    # Enter each two-track loop through one member and leave via its mate.
    # Limit the combinatorial search and let the normal solver handle edits.
    unused = set(mate)

    def visit(a):
        nonlocal budget
        if not unused:
            return []
        budget -= 1
        if budget <= 0:
            return None
        # An unused loop member with no remaining path must be the final free end.
        if (
            sum(
                not any(b != mate[t] and (b in unused or b == a) for b in options[t])
                for t in unused
            )
            > 1
        ):
            return None

        def degree(b):
            return sum(k in unused for k in options[mate[b]])

        for b in sorted((k for k in options[a] if k in unused), key=degree):
            unused.difference_update((b, mate[b]))
            rest = visit(mate[b])
            unused.update((b, mate[b]))
            if rest is not None:
                return [*options[a][b], *rest]
            if budget <= 0:
                break
        return None

    for a in sorted(mate, key=lambda t: len(options[t])):
        budget = 240
        unused.difference_update((a, mate[a]))
        rest = visit(mate[a])
        unused.update((a, mate[a]))
        if rest is not None:
            return rest


def residual_route(
    design,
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
):
    # Determine the common width axis independently in each native frame.
    by_id = {h.id: h for h in design.helices}
    lanes = {}
    track = {}
    for cluster in design.cluster_transforms:
        group = [by_id[k] for k in cluster.helix_ids if k in by_id]
        if not group:
            continue
        for dim in (0, 1):
            positions = defaultdict(set)
            for h in group:
                if not h.grid_pos:
                    return
                if h.phase_miter:
                    if not h.phase_miter.paired:
                        return
                    positions[h.grid_pos[dim]].add(
                        h.phase_miter.lane % h.phase_miter.paired.width
                    )
            if (
                positions
                and all(len(w) == 1 for w in positions.values())
                and len(positions) == len({h.grid_pos[dim] for h in group})
                and len(positions) == len(set().union(*positions.values()))
            ):
                break
        else:
            return
        for h in group:
            if h.grid_pos[dim] not in positions:
                return
            lanes[h.id] = next(iter(positions[h.grid_pos[dim]]))
            track[h.id] = h.phase_miter.paired.pair if h.phase_miter else h.id
    if set(track) != set(by_id):
        return

    def track_at(hid, bp):
        if hid in right_starts and bp >= right_starts[hid]:
            return by_id[hid].phase_miter_right.paired.pair
        return track[hid]

    ordinary = {a: i for i, (a, b) in enumerate(edges) if a[0] == b[0]}
    turns = {}
    options = defaultdict(dict)
    mate = {}
    legal = set(seam_indices)
    for (src, dst, bp), (i, clear) in pairs.items():
        a, b = edges[i]
        if head in (a, b) or tail in (a, b):
            continue
        s, t = track_at(src, bp), track_at(dst, bp)
        if clear:
            if lanes[src] ^ 1 != lanes[dst]:
                continue
            if src in returns and returns[src] != i:
                continue
            h = by_id[src]
            if (
                bp < h.bp_start + h.length_bp if a[2] == "FORWARD" else bp >= h.bp_start
            ) and i not in returns.values():
                continue
            score = bp if a[2] == "FORWARD" else -bp
            if src not in turns or score < turns[src][0]:
                turns[src] = score, i, dst
        elif i in legal:
            other = pairs.get((dst, src, bp + (1 if a[2] == "FORWARD" else -1)))
            if not other or other[0] not in legal:
                continue
            j = other[0]
            if (
                head in edges[j]
                or tail in edges[j]
                or any(v not in originals for v in (*edges[i], *edges[j]))
            ):
                continue
            options[s].setdefault(t, (i, j))

    # Each continuous track has exactly one outgoing turn at its free 3' end.
    def source_track(i):
        hid, bp, _ = edges[i][0]
        return hid, track_at(hid, bp)

    fixed_sources = {source_track(i) for i in fixed}
    turns = {k: v for k, v in turns.items() if source_track(v[1]) not in fixed_sources}
    for src, (_, i, dst) in turns.items():
        bp = edges[i][0][1]
        s, t = track_at(src, bp), track_at(dst, bp)
        if s in mate:
            return
        mate[s] = t
    if set(mate) != set(track.values()) or any(
        mate.get(t) != s for s, t in mate.items()
    ):
        return
    joins = _path(mate, options)
    if joins is None:
        return
    joins.extend(i for _, i, _ in turns.values())
    next_edge = ordinary.copy()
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
        for row, lo, hi in zip(rows, lower, upper, strict=True)
    ):
        return selected, path
