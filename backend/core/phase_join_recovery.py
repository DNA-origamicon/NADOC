"""Secondary residual schedules. Keep the same through strands and directed stem pairs."""

from dataclasses import replace

from backend.core.constants import HC_CROSSOVER_PERIOD
from backend.core.phase_join import stem_pivot
from backend.core.phase_join_residual import insert_cost, schedule
from backend.core.phase_join_routing import legal_turns


def _legal(plan, axes, turn, start):
    return next(
        legal_turns(
            axes[turn.source], axes[turn.target], plan.stem_sign, start, hc=True
        ),
        None,
    )


def apply_returns(plan, turns):
    """Replay the pre-alignment cuts by ordinal in the deterministic pairing."""
    axes = {h.id: h for h in plan.core.values()}
    turns = list(turns)
    last = -1
    for index, station in plan.return_sites:
        if not last < index < len(turns):
            raise ValueError("Invalid stem return order.")
        last = index
        turn = turns[index]
        if (station - turn.bp) * plan.stem_sign <= 0 or _legal(
            plan, axes, turn, station
        ) != station:
            raise ValueError("Invalid stem return station.")
        turns[index] = replace(turn, bp=station)
    return turns


def _advance(plan, bp, blocked):
    axes = {h.id: h for h in plan.core.values()}
    turns, _ = schedule(plan, bp)
    moves = []
    for index, turn in enumerate(turns):
        hits = [blocked[k] for k in (turn.source, turn.target) if k in blocked]
        if not hits:
            continue
        # Both axes must start beyond the last obstruction. Negative
        # stations are possible on the near flank of a grazing join.
        start = stem_pivot(plan) + plan.stem_sign * (max(hits) + 1)
        station = _legal(plan, axes, turn, start)
        if station is None:
            return None
        moves.append((index, station))
    return replace(plan, return_sites=tuple(moves)) if moves else None


def residual_plans(plan, bp, obstructions):
    """Rank viable schedules before spending time on paired or insert IK."""
    choices = []
    if obstructions:
        candidates = (_advance(p, bp, hits) for p, hits in obstructions)
    else:
        candidates = (
            replace(plan, pivot=plan.pivot + k, minimax=True)
            for k in range(HC_CROSSOVER_PERIOD)
        )
    for base in candidates:
        if base is None:
            continue
        for retry in (False, True):
            candidate = replace(base, retry=retry)
            try:
                if obstructions:
                    _, windows = schedule(candidate, bp)
                    spans = [q[3] for _, first, last in windows for q in (first, last)]
                    from backend.core.phase_join_residual import _insert_size

                    lengths = list(map(_insert_size, spans))
                    cost = max(lengths), sum(lengths), max(spans)
                else:
                    cost = insert_cost(candidate, bp)
            except ValueError:
                continue
            if cost[0] <= 16:
                choices.append(((*cost, candidate.pivot, retry), candidate))
    return [p for _, p in sorted(choices, key=lambda x: x[0])]
