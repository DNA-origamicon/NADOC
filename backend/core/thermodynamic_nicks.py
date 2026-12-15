"""Binding probabilities on the same scaffold contours as the Tfold overlay."""

from bisect import bisect_right
from itertools import pairwise

from backend.core.models import Direction
from backend.core.sequences import complement_base
from backend.core.staple_thermodynamics import binding_cost, scaffold_projection

TEMPERATURE_C = 50.0


class NickScoring:
    """One projection per design. Candidate intervals use actual nucleotide offsets."""

    def __init__(self, design):
        self.pairing, self.lengths, self.keys, _, _ = scaffold_projection(design)
        self.native = {h.id for h in design.helices if h.native_residues}
        self.report = dict(
            temperature_c=TEMPERATURE_C,
            scored_staples=0,
            fallback_staples=0,
            improved_runs=0,
            paired_nt=0,
            initial_cost=0.0,
            final_cost=0.0,
        )

    def path_cost(self, strand):
        # Use the assigned scaffold directly. Precursor sequences can be stale
        # until the final complementary sequence pass.
        domains, starts = [], [0]
        for d in strand.domains:
            opp = (
                Direction.REVERSE
                if d.direction == Direction.FORWARD
                else Direction.FORWARD
            )
            sites = [
                self.pairing.get((h, bp, opp, copy)) for h, bp, _, copy in self.keys(d)
            ]
            if not sites or d.helix_id in self.native:
                return lambda a, b: None
            domains.append(sites)
            starts.append(starts[-1] + len(sites))

        def cost(a, b):
            seqs, centers = [], []
            owner = None
            j = bisect_right(starts, a) - 1
            while a < b:
                stop = min(b, starts[j + 1])
                sites = domains[j][a - starts[j] : stop - starts[j]]
                if len(sites) < 2 or not all(sites):
                    return None
                if owner is None:
                    owner = sites[0][0]
                    length = self.lengths[owner]
                if any(
                    sid != owner or base not in ("A", "C", "G", "T")
                    for sid, _, base in sites
                ):
                    return None
                # A duplex can cross the circular sequence origin. Unwrap
                # before taking its midpoint, just as in the Tfold view.
                positions = [sites[0][1]]
                for p, q in pairwise(sites):
                    delta = q[1] - p[1]
                    if delta > length / 2:
                        delta -= length
                    if delta < -length / 2:
                        delta += length
                    positions.append(positions[-1] + delta)
                if len(set(positions)) != len(positions) or max(positions) - min(
                    positions
                ) + 1 != len(positions):
                    return None
                centers.append(sum(positions) / len(positions) % length)
                seqs.append("".join(complement_base(p[2]) for p in sites))
                a = stop
                j += 1
            distances = [
                min(abs(x - y), length - abs(x - y)) for x, y in pairwise(centers)
            ]
            return binding_cost(seqs, distances, TEMPERATURE_C)

        return cost

    def optimize(self, candidates, baseline, solve, cost):
        """Keep unsupported baseline intervals whole. Never compare partial scores."""
        index = {c[0]: i for i, c in enumerate(candidates)}
        boundaries = [
            0,
            *(index[c[0]] for c in reversed(baseline)),
            len(candidates) - 1,
        ]
        result = []
        start = 0
        initial = 0.0
        for i, j in pairwise(boundaries):
            value = cost(candidates[i][0], candidates[j][0])
            if value is None:
                if i > start:
                    result.extend(self._run(candidates, start, i, cost, initial, solve))
                    result.append(candidates[i])
                self.report["fallback_staples"] += 1
                if j != boundaries[-1]:
                    result.append(candidates[j])
                start, initial = j, 0.0
            else:
                initial += value
        if start < boundaries[-1]:
            result.extend(
                self._run(candidates, start, boundaries[-1], cost, initial, solve)
            )
        return list(reversed(result))

    def _run(self, candidates, i, j, cost, initial, solve):
        run = candidates[i : j + 1]
        chosen = solve(run, cost)
        # The original sequence-supported partition is always a feasible solution.
        if chosen is None:
            raise ValueError("Could not reproduce the baseline staple partition.")
        ordered = list(reversed(chosen))
        offsets = [run[0][0], *(c[0] for c in ordered), run[-1][0]]
        final = sum(cost(a, b) for a, b in pairwise(offsets))
        self.report["scored_staples"] += len(offsets) - 1
        self.report["improved_runs"] += int(final < initial - 1e-10)
        self.report["paired_nt"] += offsets[-1] - offsets[0]
        self.report["initial_cost"] += initial
        self.report["final_cost"] += final
        return ordered
