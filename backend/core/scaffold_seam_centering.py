"""Center reciprocal seams within their uninterrupted shared scaffold interval.

Refine a complete candidate-graph route without another integer solve. Only
already-admitted lattice edges are used. Other junctions, gaps and the nick
bound each interval; every move must retain the exact occupied connected path.
"""

from collections import defaultdict


def center_seams(edges, selected, seam_indices, head, tail):
    selected = set(selected)
    lookup = {edge: i for i, edge in enumerate(edges)}

    def path_for(indices):
        successor = {edges[i][0]: edges[i][1] for i in indices}
        if len(successor) != len(indices):
            return None
        path, seen, node = [], set(), head
        while node is not None and node not in seen:
            path.append(node)
            seen.add(node)
            node = successor.get(node)
        return path if node is None and path[-1] == tail and len(path) == len(indices) + 1 else None

    path = path_for(selected)
    if path is None:
        raise ValueError('Seam centering requires a complete open scaffold path')
    occupied = set(path)
    groups = defaultdict(list)
    seam_indices = set(seam_indices)
    for i in sorted(seam_indices):
        a, b = edges[i]
        for delta in (-1, 1):
            partner = lookup.get(((b[0], b[1] + delta, b[2]),
                                  (a[0], a[1] + delta, a[2])))
            if partner in seam_indices and i < partner:
                groups[frozenset(((a[0], a[2]), (b[0], b[2])))].append((i, partner))

    for alternatives in groups.values():
        for original in [pair for pair in alternatives if set(pair) <= selected]:
            a, b = edges[original[0]]
            low = min(edges[i][0][1] for i in original)
            high = max(edges[i][0][1] for i in original)
            arms = ((a[0], a[2]), (b[0], b[2]))
            common = {bp for hid, bp, direction in occupied
                      if (hid, direction) == arms[0]
                      and (arms[1][0], bp, arms[1][1]) in occupied}
            lo, hi = low, high
            while lo - 1 in common:
                lo -= 1
            while hi + 1 in common:
                hi += 1
            anchors = {node for i in selected - set(original)
                       if edges[i][0][0] != edges[i][1][0] for node in edges[i]}
            blocked = {bp for hid, bp, direction in anchors if (hid, direction) in arms}
            lo = max([lo] + [bp for bp in blocked if lo <= bp < low])
            hi = min([hi] + [bp for bp in blocked if high < bp <= hi])
            midpoint_sum = lo + hi
            # A sequence-start nick must not pull an otherwise central seam
            # toward an end. It only blocks moves across the strand termini.
            anchors.update((head, tail))
            nick_bps = {bp for hid, bp, direction in (head, tail) if (hid, direction) in arms}
            lo = max([lo] + [bp for bp in nick_bps if lo <= bp < low])
            hi = min([hi] + [bp for bp in nick_bps if high < bp <= hi])

            def distance(pair):
                return abs(sum(edges[i][0][1] for i in pair) - midpoint_sum)

            # Stable bp ordering resolves ties; never move a tied existing seam.
            ranked = sorted(alternatives, key=lambda pair: (distance(pair),
                            min(edges[i][0][1] for i in pair)))
            for candidate in ranked:
                if distance(candidate) >= distance(original):
                    break
                sites = {node for i in candidate for node in edges[i]}
                if not sites <= occupied or any(not lo <= n[1] <= hi or n in anchors for n in sites):
                    continue

                def backbone(i):
                    source = edges[i][0]
                    target = (source[0], source[1] + (1 if source[2] == 'FORWARD' else -1), source[2])
                    return lookup.get((source, target))

                restored = {backbone(i) for i in original}
                removed = {backbone(i) for i in candidate}
                if None in restored or not removed <= selected:
                    continue
                trial = (selected - set(original) - removed) | restored | set(candidate)
                trial_path = path_for(trial)
                if trial_path is not None and set(trial_path) == occupied:
                    selected, path = trial, trial_path
                    break
    return selected, path
