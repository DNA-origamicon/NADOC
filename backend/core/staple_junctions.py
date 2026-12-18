"""Connection-local staple routing. Strand IDs can change after every ligation."""
from backend.core.join_staple_routing import _edge, _tail, fitted_miter_join
from backend.core.topology_integrity import forced_edge, slot
from backend.core.models import Direction, LatticeType


class StapleJunctions:
    def __init__(self, design):
        axes = {h.id: h for h in design.helices}
        self.tick = 7 if design.lattice_type == LatticeType.HONEYCOMB else 8
        forced = {forced_edge(f): len(f.extra_bases or '') for f in design.forced_ligations}
        self.inserts = {}
        self.support = {}
        for s in design.staples():
            if s.is_reference:
                continue
            for a, b in zip(s.domains, s.domains[1:]):
                edge = _edge(a, b)
                if edge not in forced and not fitted_miter_join(axes, a, b):
                    continue
                self.inserts[edge] = forced.get(edge, 0)
                for key in edge:
                    self.support[key] = self.tick + _tail(axes[key[0]], key[1], edge)

    def insert_length(self, a, b):
        return self.inserts.get(_edge(a, b), 0)

    def insert_count(self, strand):
        return sum(self.insert_length(a, b) for a, b in zip(strand.domains, strand.domains[1:]))

    def carriers(self, design):
        found = set()
        ids = set()
        for s in design.staples():
            if s.is_reference:
                continue
            for a, b in zip(s.domains, s.domains[1:]):
                edge = _edge(a, b)
                if edge in self.inserts:
                    ids.add(s.id)
                    found.add(edge)
        if len(found) != len(self.inserts):
            raise ValueError("Autostaple would disconnect an authored staple junction.")
        return ids

    def allows_cut(self, domain, left, right):
        start = slot(domain.helix_id, domain.start_bp, domain.direction)
        end = slot(domain.helix_id, domain.end_bp, domain.direction)
        return left >= self.support.get(start, 0) and right >= self.support.get(end, 0)

    def blocked_boundaries(self):
        """Lower bp of each bond strictly inside a junction's supporting arm."""
        blocked = set()
        for edge in self.inserts:
            for side, key in enumerate(edge):
                hid, bp, direction = key
                step = 1 if direction == Direction.FORWARD.value else -1
                inward = step if side else -step
                for i in range(self.support[key] - 1):
                    blocked.add((hid, bp + i * inward + min(0, inward), direction))
        return blocked

    def trim_connections(self, design, before, merge_limit, maximum, excluded):
        """Withdraw only new bows that close cycles or prevent a legal partition."""
        from backend.core.crossover_positions import scaffold_seam_positions
        from backend.core.experimental_autostaple import ExperimentalAutostaple
        from backend.core.experimental_nicks import _candidates, _solve
        from backend.core.lattice import make_nick
        from backend.core.sequences import _build_loop_skip_map
        from backend.core.topology_integrity import half_slot

        original = {x.id for x in before.crossovers}
        new = {frozenset((half_slot(x.half_a), half_slot(x.half_b))): x.id
               for x in design.crossovers if x.id not in original}
        if not self.inserts or not new:
            return design, 0
        # Use the same default ceiling as ordinary nick balancing. The merge
        # target alone is a preference, not a reason to discard a valid bow.
        limit = maximum or max(60, merge_limit)
        policy = ExperimentalAutostaple()
        marks = _build_loop_skip_map(design)
        seams = scaffold_seam_positions(design)
        removed = set()
        carriers = self.carriers(design) - excluded
        result = design
        pending = [s for s in design.staples() if s.id in carriers]
        while pending:
            s = pending.pop()
            closing = frozenset(_edge(s.domains[-1], s.domains[0]))
            if closing in new:
                removed.add(new[closing])
            options = list(_candidates(s, marks, seams, self))
            if options[-1][0] <= limit or _solve(options, policy, limit, 3, None) is not None:
                continue
            # An uninterrupted series of short bridge arms may have no legal
            # nick. Reopen a newly added crossover near its center and retry.
            choices = []
            for i, (a, b) in enumerate(zip(s.domains, s.domains[1:]), 1):
                key = frozenset(_edge(a, b))
                if key in new:
                    choices.append((abs(2 * i - len(s.domains)), i, new[key]))
            if not choices:
                if maximum:
                    raise ValueError(f"Cannot split a protected junction within {limit} nt.")
                continue
            _, i, xid = min(choices)
            d = s.domains[i - 1]
            result = make_nick(result, d.helix_id, d.end_bp, d.direction,
                               predicate=lambda strand: strand.id == s.id)
            removed.add(xid)
            index = next(i for i, strand in enumerate(result.strands) if strand.id == s.id)
            pending.extend(result.strands[index:index + 2])
        if removed:
            result = result.copy_with(crossovers=[x for x in result.crossovers if x.id not in removed])
        return result, len(removed)

    def ports(self):
        """Linearization must stop at each directed join, even on a continuous track."""
        ports = {}
        for edge in self.inserts:
            for i, (hid, bp, direction) in enumerate(edge):
                left = (direction == Direction.FORWARD.value) == (i == 0)
                ports.setdefault((hid, direction), set()).add(bp if left else bp - 1)
        return ports

    def reconnect(self, design):
        """Restore exactly the recorded 3′→5′ edges after tick nicking."""
        from backend.core.lattice import _ligate
        remaining = {s.id: s for s in design.strands}
        starts, ends = {}, {}

        def index(s):
            first, last = s.domains[0], s.domains[-1]
            starts[slot(first.helix_id, first.start_bp, first.direction)] = s.id
            ends[slot(last.helix_id, last.end_bp, last.direction)] = s.id

        for s in design.staples():
            if s.domains and not s.is_reference:
                index(s)
        for a, b in sorted(self.inserts):
            if a not in ends or b not in starts:
                continue  # Already internal to an excluded strand.
            left, right = remaining[ends.pop(a)], remaining[starts.pop(b)]
            if left.id == right.id:
                raise ValueError("No available duplex nick for a closed staple junction path.")
            pair = design.model_copy(update={"strands": [left, right]})
            joined = _ligate(pair, left, right).strands[0]
            remaining[left.id] = joined
            del remaining[right.id]
            index(joined)
        result = design.copy_with(strands=list(remaining.values()))
        self.carriers(result)
        return result
