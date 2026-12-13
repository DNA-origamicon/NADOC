"""Construct rectangular miter routes from the router's admitted directed edges."""
from collections import defaultdict


def _orders(cells):
    """Walk the rectangle in strips. Reserve one column for the return path."""
    rows, cols = (sorted({pos[i] for pos in cells}) for i in (0, 1))
    if len(rows) * len(cols) != len(cells) or min(len(rows), len(cols)) < 2:
        return
    for transpose in (False, True):
        height, width = (cols, rows) if transpose else (rows, cols)
        if len(height) % 2:
            continue
        order = [(r, c) for i, r in enumerate(height)
                 for c in (width[1:] if i % 2 == 0 else width[:0:-1])]
        order.extend((r, width[0]) for r in reversed(height))
        if transpose:
            order = [(c, r) for r, c in order]
        yield order
        yield order[1:] + order[:1]


def rectangular_route(helices, originals, edges, pairs, fixed, head, tail, seams, seam_indices,
                      rows, lower, upper):
    """Join successive pairs of tracks with one reciprocal seam between each pair.

    The two outer end turns of each pair make a cycle. A reciprocal exchange
    between adjacent cycles combines them. Seamless routing instead takes one
    cycle of end turns around the entire rectangle. The chosen nick opens the
    resulting cycle. Any missing edge or failed constraint defers to the solver.
    """
    cells = {h.grid_pos for h in helices.values() if h.phase_miter}
    if not cells or len(helices) != 2 * len(cells) or len(fixed) != len(cells):
        return None
    if any(not h.phase_miter or not h.phase_miter.scaffold_join for h in helices.values()):
        return None
    ordinary = {a: i for i, (a, b) in enumerate(edges) if a[0] == b[0]}
    turns, swaps = defaultdict(list), defaultdict(list)
    legal = set(seam_indices)
    for (src, dst, bp), (i, clear) in pairs.items():
        a, b = edges[i]
        if head in (a, b) or tail in (a, b):
            continue
        left, right = helices[src], helices[dst]
        key = left.grid_pos, right.grid_pos
        if left.phase_miter.moving != right.phase_miter.moving:
            continue
        if clear:
            if left.phase_miter.moving != (a[2] == "FORWARD"):
                continue
            # The outer end is low on the fixed side and high on the moving side.
            turns[key].append((-bp if left.phase_miter.moving else bp, i))
        elif i in legal:
            partner = pairs.get((dst, src, bp + (1 if a[2] == "FORWARD" else -1)))
            if not partner or partner[0] not in legal:
                continue
            j = partner[0]
            if head in edges[j] or tail in edges[j] or any(k not in originals for k in (*edges[i], *edges[j])):
                continue
            swaps[key].append((i, j))

    for order in _orders(cells):
        joins = []
        for k, cell in enumerate(order):
            key = cell, order[(k + 1) % len(order)]
            if not seams or k % 2 == 0:
                directions = (key, key[::-1]) if seams else (key,)
                if any(not turns[d] for d in directions):
                    break
                joins.extend(min(turns[d])[1] for d in directions)
            elif k + 1 < len(order):
                if not swaps[key]:
                    break
                joins.extend(swaps[key][0])
        else:
            # Trace the actual path. Discard incomplete or cyclic proposals and
            # enforce all integer constraints including mandatory sites and caps.
            next_edge = ordinary.copy()
            next_edge.update((edges[i][0], i) for i in [*fixed, *joins])
            node, path, visited, selected = head, [], set(), set()
            while node not in visited:
                visited.add(node)
                path.append(node)
                if node == tail or node not in next_edge:
                    break
                i = next_edge[node]
                selected.add(i)
                node = edges[i][1]
            if node != tail or not originals.keys() <= visited or not set(joins) <= selected:
                continue
            if all(lo <= sum(c for i, c in row.items() if i in selected) <= hi
                   for row, lo, hi in zip(rows, lower, upper, strict=True)):
                return selected, path
    return None
