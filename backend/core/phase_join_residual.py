"""Phase-ranked through-staple cuts and lattice-constrained scaffold returns."""

from dataclasses import replace
from uuid import uuid5, NAMESPACE_URL
from functools import lru_cache
import numpy as np
from backend.core.phase_join_routing import stem_turns, staple_windows
from backend.core.phase_join_sections import HostArmTooShort
from backend.core.phase_join_retry import InsertLengthError, align_returns
from backend.core.phase_miter import table, RISE
from backend.core.phase_miter_fit import virtual
from backend.core.constants import HC_CROSSOVER_PERIOD
from backend.core.models import Crossover, HalfCrossover, ForcedLigation, Direction
from backend.core.scaffold_reset import _set_helix_extent
from backend.core.scaffold_invariants import MIN_SSDNA_MARGIN


def _insert_size(span):
    # Allow one base of slack. Chemical closure is checked separately.
    return max(3, int(np.ceil(span / 0.55)) + 1)


def project(plan, pivot):
    """Registered native terminal residues on the two unchanged duplexes."""

    from backend.core import phase_miter_honeycomb

    bank = phase_miter_honeycomb.table() if plan.hex_section else table()

    @lru_cache(None)
    def site(hid, bp, tip):
        h = lookup[hid]
        parity = sum(h.grid_pos) % 2
        q = bank.master[parity, 1 - parity, bp % bank.master.shape[2], 0] + [
            h.axis_start.x,
            h.axis_start.y,
            bp * RISE,
        ]
        if hid in stem:
            q = (q - plan.center - [0, 0, pivot * RISE]) @ plan.rotation.T + plan.hinge
        return q[8] if tip else virtual(q[None])[0]

    stem = {h.id: h for h in plan.core.values()}
    lookup = {**stem, **{h.id: h for h in plan.through.values()}}
    return site


def schedule(plan, bp):
    """Select both sides of each cut together to limit the longer of the two spans."""
    from backend.core.phase_join import stem_pivot

    sign = plan.stem_sign
    pivot = stem_pivot(plan)
    turns = stem_turns(plan.core, sign, pivot, beam=plan.beam, span=plan.span)
    if plan.return_sites:
        from backend.core.phase_join_recovery import apply_returns

        turns = apply_returns(plan, turns)
    caps = {hid: t.bp for t in turns for hid in (t.source, t.target)}
    point = project(plan, pivot)
    chosen = []
    windows = staple_windows(
        plan.through, plan.core, plan.depth, bp, span=plan.span, beam=plan.beam
    )
    if plan.retry and plan.beam.angle != 90:
        turns, centers = align_returns(plan, pivot, turns, windows, caps)
    else:
        centers = [round(win.center - 0.5) for win in windows]
    margin_cost, radius = (0.08, 7) if plan.retry else (0.1, 4)
    if plan.minimax:
        margin_cost, radius = 0.0, 20
    margins = 8 if plan.minimax else 4
    for win, center in zip(windows, centers, strict=True):

        def bridge(hid, index, inward):
            def rank(n):
                anchor = caps[hid] + sign * n
                a = point(hid, anchor, inward)
                b = point(win.through, index, not inward)
                span = float(np.linalg.norm(a - b))
                return span + margin_cost * (n - MIN_SSDNA_MARGIN), anchor, span

            _, anchor, span = min(
                rank(n)
                for n in range(MIN_SSDNA_MARGIN, MIN_SSDNA_MARGIN + margins)
                if 0 < caps[hid] + sign * n < plan.stem_length - 1
            )
            return hid, anchor, index, span

        def score(cut):
            first, last = [bridge(*args) for args in win.ports(cut)]
            span = first[-1], last[-1]
            penalty = (
                0.02 * abs(cut - center)
                if plan.retry
                else 0.045 * abs(cut + 0.5 - win.center)
            )
            # Preserve arithmetic order on replay of existing records.
            if plan.minimax:
                cost = (max(span), 0.3 * sum(span) + penalty)
            else:
                cost = max(span) + 0.3 * sum(span) + penalty
            return cost, cut, first, last

        cuts = range(max(1, center - radius), min(plan.length - 2, center + radius + 1))
        if not cuts:
            if plan.retry and plan.beam.angle != 90:
                return schedule(replace(plan, retry=False), bp)
            raise HostArmTooShort("Move the attachment farther from the crossbar end.")
        _, cut, first, last = min(score(k) for k in cuts)
        # A recovered paired cut may already work with the original returns.
        # Keep those if advancing a turn would exceed the insert limit.
        if plan.retry and _insert_size(max(first[-1], last[-1])) > 16:
            return schedule(replace(plan, retry=False), bp)
        chosen.append((win, first, last))
    return turns, chosen


def stitch(design, plan, bp, seed):
    turns, windows = schedule(plan, bp)

    def uid(key):
        return str(uuid5(NAMESPACE_URL, f"phase-join/{seed}/core/{key}"))

    axes = {h.id: h for h in plan.core.values()}
    tracks = {
        (s.domains[0].helix_id, s.is_scaffold): s
        for s in design.strands
        if len(s.domains) == 1
    }
    removed = set()

    def take(hid, scaf):
        strand = tracks[hid, scaf]
        removed.add(strand.id)
        return strand

    strands = []
    crosses = []
    links = []
    bridges = []
    updated = {}
    far = plan.stem_length - 1 if plan.stem_sign == 1 else 0

    def tip(hid, scaf, index, inward):
        s = take(hid, scaf)
        a, b = (far, index) if inward else (index, far)
        dom = s.domains[0]
        if (a < b) != (dom.direction == Direction.FORWARD):
            raise ValueError("Invalid stem polarity.")
        return dom.model_copy(update=dict(start_bp=a, end_bp=b))

    for t in turns:
        a, b = tip(t.source, True, t.bp, True), tip(t.target, True, t.bp, False)
        for k in (t.source, t.target):
            updated[k] = _set_helix_extent(axes[k], min(t.bp, far), max(t.bp, far))
        strands.append(
            take(t.source, True).model_copy(
                update=dict(domains=[a, b], routing_seed=[])
            )
        )
        crosses.append(
            Crossover(
                id=uid(t.source),
                half_a=HalfCrossover(helix_id=t.source, index=t.bp, strand=a.direction),
                half_b=HalfCrossover(helix_id=t.target, index=t.bp, strand=b.direction),
                process_id="phase_join_return",
            )
        )

    def connect(a, b, span):
        n = _insert_size(span)
        if n > 16:
            raise InsertLengthError(
                "The staple needs more than 16 bases. Change the attachment or depth."
            )
        lid = uid(f"{a.helix_id}/{b.helix_id}")
        links.append(
            ForcedLigation(
                id=lid,
                three_prime_helix_id=a.helix_id,
                three_prime_bp=a.end_bp,
                three_prime_direction=a.direction,
                five_prime_helix_id=b.helix_id,
                five_prime_bp=b.start_bp,
                five_prime_direction=b.direction,
                extra_bases="T" * n,
            )
        )
        bridges.append(
            dict(
                role="residual",
                strand_kind="staple",
                extra_bases=n,
                from_helix_id=a.helix_id,
                to_helix_id=b.helix_id,
            )
        )

    for h in plan.through.values():
        s = take(h.id, False)
        dom = s.domains[0]
        group = sorted(
            [(a, b) for win, a, b in windows if win.through == h.id],
            key=lambda pair: pair[0][2],
            reverse=dom.direction == Direction.REVERSE,
        )
        start = dom.start_bp
        prev = None
        for idx, (a, b) in enumerate([*group, (None, None)]):
            end = a[2] if a else dom.end_bp
            if (start < end) != (dom.direction == Direction.FORWARD) or start == end:
                raise ValueError("Overlapping through cuts.")
            d = dom.model_copy(update=dict(start_bp=start, end_bp=end))
            parts = [d]
            if prev:
                src = tip(prev[0], False, prev[1], True)
                parts.insert(0, src)
                connect(src, d, prev[-1])
            if a:
                dst = tip(a[0], False, a[1], False)
                parts.append(dst)
                connect(d, dst, a[-1])
                start = b[2]
                prev = b
            strands.append(
                s.model_copy(
                    update=dict(
                        id=s.id if not idx else uid(f"{h.id}/section/{idx}"),
                        domains=parts,
                        routing_seed=[],
                    )
                )
            )
    if len(links) != len(plan.core):
        raise ValueError("Incomplete residual staple coverage.")
    return design.model_copy(
        update=dict(
            helices=[updated.get(h.id, h) for h in design.helices],
            strands=[s for s in design.strands if s.id not in removed] + strands,
            forced_ligations=links,
            crossovers=crosses,
        )
    ), bridges


def insert_cost(plan, bp):
    _, windows = schedule(plan, bp)
    counts = [_insert_size(port[-1]) for _, a, b in windows for port in (a, b)]
    return max(counts), sum(counts)


def preferred_plan(plan, bp):
    """Prefer a shorter legal return when the initial insert reaches its limit."""
    if not plan.core or plan.beam.angle == 90:
        return plan
    try:
        longest, _ = insert_cost(plan, bp)
        if longest == 16:
            aligned = replace(plan, retry=True)
            if insert_cost(aligned, bp)[0] <= 12:
                return aligned
    except ValueError:
        pass
    return plan


def register_returns(plan, bp):
    """Search at most one honeycomb repeat if a through staple is too long."""
    if not plan.core or plan.beam.angle == 90:
        return plan
    try:
        if insert_cost(plan, bp)[0] <= 16:
            return plan
    except ValueError:
        return plan
    best = (17, float("inf"))
    choice = plan
    for k in range(1, HC_CROSSOVER_PERIOD):
        trial = replace(plan, pivot=plan.pivot + k)
        try:
            cost = insert_cost(trial, bp)
        except ValueError:
            continue
        if cost < best:
            choice, best = trial, cost
            if best[0] <= 14:
                break
    return choice
