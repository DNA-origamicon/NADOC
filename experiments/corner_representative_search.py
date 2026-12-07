"""Deterministic bounded search of shared representative assignments."""

from itertools import combinations, product


def assignments(candidate_count, slot_count, maximum, budget=500):
    """Try fewer representatives first; each yielded subset is actually used."""
    emitted = 0
    for count in range(2, min(maximum, candidate_count) + 1):
        for subset in combinations(range(candidate_count), count):
            for assignment in product(subset, repeat=slot_count):
                if set(assignment) != set(subset):
                    continue
                if emitted >= budget:
                    return
                emitted += 1
                yield assignment
