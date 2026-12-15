"""Local alignment of free staple nicks to exposed overhang pairs."""

from itertools import pairwise

from backend.core.crossover_positions import crossover_neighbor
from backend.core.lattice import OverhangExterior, overhang_candidate_error
from backend.core.models import Direction, LatticeType


class OverhangNicks:
    def __init__(self, design):
        self.design = design
        self.axes = {h.id: h for h in design.helices}
        self.exterior = OverhangExterior(design)
        # At most half the spacing between successive staple crossover pairs.
        self.radius = 4 if design.lattice_type == LatticeType.SQUARE else 3
        self.report = dict(
            radius_bp=self.radius, aligned_nicks=0, moved_nicks=0, cost_change=0.0
        )

    def compatible(self, nick):
        hid, bp, direction = nick
        h = self.axes[hid]
        if h.grid_pos is None:
            return False
        other = bp + (1 if direction == Direction.FORWARD else -1)
        lattice = self.design.lattice_type
        cell = crossover_neighbor(lattice, *h.grid_pos, bp)
        if cell is None or crossover_neighbor(lattice, *h.grid_pos, other) != cell:
            return False
        return all(
            overhang_candidate_error(
                self.design, h, end, direction, *cell, exterior=self.exterior
            )
            is None
            for end in (bp, other)
        )

    def _options(self, cut, by_offset):
        offset, nick, clearance = cut
        if self.compatible(nick):
            self.report["aligned_nicks"] += 1
            return [cut]
        hid, bp, direction = nick
        step = 1 if direction == Direction.FORWARD else -1
        options = [cut]
        for sign in (-1, 1):
            for distance in range(1, self.radius + 1):
                delta = sign * distance
                candidate = by_offset.get(offset + delta)
                # Require an unbroken run of legal cuts in this same domain.
                # This also stops at a skip, loop, scaffold seam or crossover.
                if not candidate or candidate[1] != (hid, bp + step * delta, direction):
                    break
                if candidate[2] >= min(clearance, 7) and self.compatible(candidate[1]):
                    options.append(candidate)
        return options

    def align(self, candidates, cuts, policy, maximum, cost):
        """Keep the nick count and solve nearby moves jointly in path order.

        Only an exposed pair may displace an original cut. Never worsen a
        length violation, cross a scoreable-run boundary, or remove an
        already aligned nick. The unchanged partition is always feasible.
        """
        if not cuts:
            return cuts
        by_offset = {c[0]: c for c in candidates}
        original = [candidates[0], *reversed(cuts), candidates[-1]]
        layers = [
            [original[0]],
            *(self._options(c, by_offset) for c in original[1:-1]),
            [original[-1]],
        ]
        if all(len(layer) == 1 for layer in layers):
            return cuts
        values = [cost(a[0], b[0]) for a, b in pairwise(original)]
        best = {original[0]: (0, 0.0, 0)}
        parents = []
        for i, (start, end) in enumerate(pairwise(original)):
            length = end[0] - start[0]
            lower = min(policy.min_length, length)
            upper = min(maximum, max(length, policy.max_merged_length))
            winners, previous = {}, {}
            for right in layers[i + 1]:
                shift = abs(right[0] - end[0])
                if shift and (values[i] is None) != (values[i + 1] is None):
                    continue
                for left, (moves, energy, distance) in best.items():
                    if not lower <= right[0] - left[0] <= upper:
                        continue
                    value = cost(left[0], right[0])
                    if (value is None) != (values[i] is None):
                        continue
                    rank = (
                        moves - bool(shift),
                        energy + (value or 0.0),
                        distance + shift,
                    )
                    if right not in winners or rank < winners[right]:
                        winners[right], previous[right] = rank, left
            best = winners
            parents.append(previous)
        cursor = original[-1]
        moved = -best[cursor][0]
        self.report["cost_change"] += best[cursor][1] - sum(
            value for value in values if value is not None
        )
        self.report["moved_nicks"] += moved
        self.report["aligned_nicks"] += moved
        result = []
        for previous in reversed(parents[1:]):
            cursor = previous[cursor]
            result.append(cursor)
        return result
