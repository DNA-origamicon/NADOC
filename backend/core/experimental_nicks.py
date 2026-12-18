"""Partition connected, ordinary staple paths without changing their crossover graph."""

from backend.core.lattice import _ligate, _ligate_and_merge, make_nick
from backend.core.models import Direction, StrandType
from backend.core.sequences import _build_loop_skip_map, domain_bp_range
from backend.core.staple_length_limit import staple_lengths


def _paths(staples, *, balance_cycles=False):
    """Adjacent free ends can share a path. Leave one original break in each cycle."""
    starts = {
        (d.helix_id, d.start_bp, d.direction): s.id
        for s in staples.values()
        for d in s.domains[:1]
    }
    following = {}
    for s in staples.values():
        d = s.domains[-1]
        step = 1 if d.direction == Direction.FORWARD else -1
        other = starts.get((d.helix_id, d.end_bp + step, d.direction))
        if other is not None:
            following[s.id] = other
    incoming = set(following.values())
    seen = set()
    for key in sorted(staples, key=lambda k: k in incoming):
        path = []
        while key is not None and key not in seen:
            seen.add(key)
            path.append(staples[key])
            key = following.get(key)
        if balance_cycles and len(path) > 1 and key == path[0].id:
            # Every cycle needs a break. Keep a well-centered break instead
            # of anchoring an arbitrary short end from the growth pass.
            def margin(i):
                left, right = path[i - 1].domains[-1], path[i].domains[0]
                a = abs(left.start_bp - left.end_bp) + 1
                b = abs(right.start_bp - right.end_bp) + 1
                return min(a, b), -abs(a - b)

            pivot = max(range(len(path)), key=margin)
            path = path[pivot:] + path[:pivot]
        if path:
            yield path


def _candidates(strand, marks, seams, junctions=None):
    """Index each potential cut by actual nt count and its two terminal spans."""
    total = 0
    yield total, None, 0
    for index, d in enumerate(strand.domains):
        if junctions is not None and index:
            total += junctions.insert_length(strand.domains[index - 1], d)
        positions = list(domain_bp_range(d))
        protected = seams.get(d.helix_id, ())
        weights = [max(0, 1 + marks.get((d.helix_id, bp), 0)) for bp in positions]
        span = sum(weights)
        left = 0
        for i, (bp, weight) in enumerate(zip(positions, weights)):
            left += weight
            if i + 1 == len(positions) or weight != 1 or weights[i + 1] != 1:
                continue
            # A nick across the reciprocal scaffold crossover would interrupt
            # the staple that spans the seam. Apply this in either direction.
            if bp in protected and positions[i + 1] in protected:
                continue
            clearance = min(left, span - left, i + 1, len(positions) - i - 1)
            if junctions is not None and not junctions.allows_cut(
                    d, min(left, i + 1), min(span - left, len(positions) - i - 1)):
                continue
            if clearance >= 3:
                yield total + left, (d.helix_id, bp, d.direction), clearance
        total += span
    yield total, None, 0


def _partition(
    strand, marks, policy, maximum, *, version, seams, scoring=None, alignment=None, junctions=None
):
    """Find the lowest-cost path through legal cuts in traversal order.

    Version 2 honors the minimum whenever the entire path admits it, including
    cuts inside consecutive 7/8 bp domains. On infeasible paths minimize the
    number and severity of undersized staples before optimizing clearance.
    Version 1 retains the original clearance-first ordering for replay.
    """
    cuts = list(_candidates(strand, marks, seams, junctions))

    def solve(options, cost):
        return _solve(options, policy, maximum, version, cost)

    baseline = solve(cuts, None)
    if scoring is None or baseline is None:
        return baseline
    # Offsets in the thermodynamic projection omit unpaired junction inserts.
    # Keep the length-based partition only for paths with those extra bases.
    if junctions is not None and junctions.insert_count(strand):
        scoring.report["fallback_staples"] += len(baseline) + 1
        return baseline
    cost = scoring.path_cost(strand)
    chosen = scoring.optimize(cuts, baseline, solve, cost)
    if alignment is None:
        return chosen
    return alignment.align(cuts, chosen, policy, maximum, cost)


def _solve(cuts, policy, maximum, version, binding):
    upper = min(policy.max_merged_length, maximum or policy.max_merged_length)
    minimum = min(policy.min_length, upper)
    target = (minimum + upper) // 2
    limit = maximum or max(upper, cuts[-1][0])
    best = [((0, 0, 0, 0, 0.0, 0), None)]
    for j in range(1, len(cuts)):
        end, nick, clearance = cuts[j]
        loss = max(0, 7 - clearance) if nick else 0
        winner = None
        for i in range(j - 1, -1, -1):
            n = end - cuts[i][0]
            if n > limit:
                break
            if n < 7 or best[i] is None:
                continue
            count, deficit, short, gap, energy, cost = best[i][0]
            missing = max(0, minimum - n)
            constraints = (
                count + (version >= 2 and missing > 0),
                deficit + (missing * missing if version >= 2 else 0),
                short + loss * loss,
                gap + missing * missing + max(0, n - upper) ** 2,
            )
            if winner is not None and constraints > winner[0][:4]:
                continue
            if binding is not None:
                edge = binding(cuts[i][0], end)
                if edge is None:
                    continue
                energy += edge
            score = (*constraints, energy, cost + (n - target) ** 2)
            if winner is None or score < winner[0]:
                winner = score, i
        best.append(winner)
    if best[-1] is None:
        return None
    chosen = []
    j = len(best) - 1
    while best[j][1]:
        j = best[j][1]
        chosen.append(cuts[j])
    return chosen


def _absorb_bridge_tips(design, bridges, free, policy, maximum, corner_links):
    """A short straight remnant may extend the outside of a bridge without moving a port."""
    if not bridges:
        return design, 0
    from backend.core.backbone_continuations import fitted_miter_join
    from backend.core.topology_integrity import forced_edge, slot

    axes = {h.id: h for h in design.helices}
    authored = {
        forced_edge(f)
        for f in design.forced_ligations
        if f.phase_join_steps or f.id in corner_links
    }

    def bridge_edge(a, b):
        edge = (
            slot(a.helix_id, a.end_bp, a.direction),
            slot(b.helix_id, b.start_bp, b.direction),
        )
        return edge in authored or fitted_miter_join(axes, a, b)

    lengths, _ = staple_lengths(design)
    cap = min(maximum or policy.max_merged_length, policy.max_merged_length)
    extensions = {e.strand_id for e in design.extensions}
    tips = {}
    for s in design.strands:
        if s.id not in bridges or s.id in extensions or s.loops:
            continue
        if not all(bridge_edge(a, b) for a, b in zip(s.domains, s.domains[1:])):
            continue  # Preserve bridges that also carry unrelated connections.
        for first, d in ((True, s.domains[0]), (False, s.domains[-1])):
            step = 1 if d.direction == Direction.FORWARD else -1
            bp = d.start_bp - step if first else d.end_bp + step
            tips[d.helix_id, bp, d.direction, first] = s.id
    absorbed = 0
    for s in design.strands:
        if (
            s.id not in free
            or len(s.domains) != 1
            or lengths[s.id] >= policy.min_length
        ):
            continue
        d = s.domains[0]
        for first, bp in ((True, d.end_bp), (False, d.start_bp)):
            sid = tips.get((d.helix_id, bp, d.direction, first))
            if sid is None or lengths[sid] + lengths[s.id] > cap:
                continue
            bridge = design.find_strand(sid)
            a, b = (s, bridge) if first else (bridge, s)
            design = _ligate_and_merge(design, a, b, keep=bridge)
            lengths[sid] += lengths[s.id]
            absorbed += 1
            break
    return design, absorbed


def balance_nicks(
    design,
    policy,
    maximum,
    outside,
    bridges,
    corner_links,
    *,
    version,
    thermodynamic=False,
    junctions=None,
    movable=frozenset(),
):
    from backend.api.routes_assign_sequences import _locked_and_overhang_staple_ids
    from backend.core.crossover_positions import scaffold_seam_positions

    locked, overhang = _locked_and_overhang_staple_ids(design)
    lengths, special = staple_lengths(design)
    frozen = outside | overhang | ((bridges | locked | special) - movable)
    staples = {
        s.id: s
        for s in design.strands
        if s.strand_type == StrandType.STAPLE
        and not s.is_reference
        and s.domains
        and s.id not in frozen
        and not s.loops
    }
    marks = _build_loop_skip_map(design)
    scoring = alignment = None
    if thermodynamic:
        from backend.core.thermodynamic_nicks import NickScoring

        scoring = NickScoring(design)
        if version >= 4 and policy.preserve_overhang_nicks:
            from backend.core.overhang_nicks import OverhangNicks

            alignment = OverhangNicks(design)
    seams = scaffold_seam_positions(design) if version >= 2 else {}
    result = design
    tight = added = removed = 0
    for path in _paths(staples, balance_cycles=version >= 3):
        combined = result
        strand = path[0]
        for following in path[1:]:
            combined = _ligate(combined, strand, following)
            strand = combined.find_strand(strand.id)
        limit = maximum
        if version >= 3 and maximum is None:
            # Default ordering target for ordinary paths. Leave protected
            # staples intact unless the caller requests an explicit hard cap.
            limit = max(60, policy.max_merged_length)
        anchored = any(s.id in movable for s in path)
        cuts = _partition(
            strand,
            marks,
            policy,
            limit,
            version=version,
            seams=seams,
            junctions=junctions if anchored else None,
            scoring=scoring,
            alignment=alignment,
        )
        if cuts is None:
            if scoring is not None:
                scoring.report["fallback_staples"] += len(path)
            if maximum and any(lengths[s.id] > maximum for s in path):
                raise ValueError(
                    f"Cannot meet the {maximum} nt maximum on this staple path "
                    "without cutting near a junction, loop or skip. Increase the maximum."
                )
            # Retain the existing nicks when no better partition is legal.
            continue
        removed += len(path) - 1
        result = combined
        for _, (hid, bp, direction), clearance in cuts:
            result = make_nick(
                result, hid, bp, direction, predicate=lambda s: s.id == strand.id
            )
            tight += clearance < 7
            added += 1
    free = {
        s.id
        for s in result.strands
        if s.strand_type == StrandType.STAPLE
        and not s.is_reference
        and not s.loops
        and s.id not in frozen
    }
    result, absorbed = _absorb_bridge_tips(
        result, bridges - movable, free, policy, maximum, corner_links
    )
    return result, dict(
        **({"thermodynamics": scoring.report} if scoring is not None else {}),
        **({"overhang_alignment": alignment.report} if alignment is not None else {}),
        removed_nicks=removed + absorbed,
        placed_nicks=added,
        tight_nicks=tight,
        absorbed_tips=absorbed,
    )
