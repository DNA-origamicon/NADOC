"""Keep a selected scaffold end turn at the final occupied track boundary."""
from collections import defaultdict


def constrain_end_turns(edges, pairs, ranges, incoming, constraint):
    """An end turn and a farther occupied site cannot both be selected.

    Candidate end turns are classified against the original material. Optional
    end extensions must not turn them into unpaired interior crossovers later.
    Incoming-edge sums are the existing graph's binary node-occupancy variables.
    """
    tracks = defaultdict(list)
    for node in incoming:
        tracks[node[0], node[2]].append(node)
    bounds = {track: (min(bps), max(bps)) for track, bps in ranges.items()}
    for i, clear in pairs.values():
        if not clear:
            continue
        forbidden = set()
        for hid, bp, direction in edges[i]:
            lo, hi = bounds[hid, direction]
            for node in tracks[hid, direction]:
                if (bp <= lo and node[1] < bp) or (bp >= hi and node[1] > bp):
                    forbidden.add(node)
        for node in sorted(forbidden):
            constraint({i: 1, **dict.fromkeys(incoming[node], 1)}, 0, 1)
