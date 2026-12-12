"""Incremental native nucleotide-slot occupancy, indexed by helix/direction.

Initialization reads every strand once. Subsequent transactions supply only
added/replaced/deleted strands. A lane update visits domains on affected lanes,
never unrelated helices. Long domains remain intervals, not per-base arrays.
These are validation projections, not authored molecular documents.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from threading import RLock

from backend.core.part_dependencies import Dependencies, Resource


@dataclass(frozen=True)
class Interval:
    helix: str
    direction: str
    start: int
    end: int  # inclusive, independent of traversal direction

    @property
    def lane(self):
        return self.helix, self.direction


@dataclass(frozen=True)
class Conflict:
    helix: str
    direction: str
    start: int
    end: int
    strands: tuple[str, ...]

    def as_dict(self):
        return dict(helix_id=self.helix, direction=self.direction, bp=self.start,
                    bp_end=self.end, strand_ids=list(self.strands))


@dataclass(frozen=True)
class OccupancyChange:
    owner: object
    revision: int
    replacements: tuple
    removed: tuple[str, ...]
    lanes: tuple


def occupancy_resource(lane):
    return Resource('occupancy-lane', json.dumps(lane, separators=(',', ':')))


def project(strand):
    if strand.is_reference:
        return ()
    return tuple(Interval(d.helix_id, getattr(d.direction, 'value', d.direction),
                          min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp))
                 for d in strand.domains)


def _sweep(lane, claimants):
    events = defaultdict(Counter)
    for identity, intervals in claimants.items():
        for interval in intervals:
            events[interval.start][identity] += 1
            events[interval.end + 1][identity] -= 1
    active, count, previous = Counter(), 0, None
    rows, total = [], 0
    for position in sorted(events):
        if count > 1 and previous is not None:
            total += position - previous
            rows.append(Conflict(*lane, previous, position - 1, tuple(sorted(active.elements()))))
        for identity, delta in events[position].items():
            active[identity] += delta
            count += delta
            if not active[identity]:
                del active[identity]
        previous = position
    return tuple(rows), total


class OccupancyIndex:
    """Session-private index; call updates under the same owner as publication.

    Invalid patch inputs do not modify the index. This is only the occupancy
    check: skip coverage, structural references and other native checks remain
    separate. Duplicate IDs are refused, not silently coalesced.
    """
    def __init__(self, strands, *, revision=0):
        self._owner = object()
        self._revision = revision
        self._strands = {}
        self._lanes = {}
        self._conflicts = {}
        self._total = 0
        self._lock = RLock()
        for strand in strands:
            if strand.id in self._strands:
                raise ValueError('Duplicate strand identity')
            intervals = project(strand)
            self._strands[strand.id] = intervals
            for lane in {i.lane for i in intervals}:
                self._lanes.setdefault(lane, {})[strand.id] = tuple(i for i in intervals if i.lane == lane)
        for lane, claims in self._lanes.items():
            rows, total = _sweep(lane, claims)
            if rows:
                self._conflicts[lane] = (rows, total)
            self._total += total

    def prepare(self, replacements, removed=(), *, expected_revision):
        """Stage a complete changed-strand set without changing live evidence.

        Replacement includes creation. Deletion must name an existing identity;
        reusing an identity requires replacement, never delete+add in one patch.
        """
        replacements = list(replacements)
        deleted = tuple(removed)
        patch = {s.id: project(s) for s in replacements}
        if (len(patch) != len(replacements) or len(set(deleted)) != len(deleted)
                or set(patch) & set(deleted)):
            raise ValueError('Ambiguous strand change set')
        with self._lock:
            if expected_revision != self._revision:
                raise ValueError('Occupancy revision mismatch')
            if any(identity not in self._strands for identity in deleted):
                raise ValueError('Deleted strand is absent')
            touched = set(patch) | set(deleted)
            lanes = {i.lane for identity in touched for i in self._strands.get(identity, ())}
            lanes.update(i.lane for intervals in patch.values() for i in intervals)
            # Stage all affected lanes before changing the owned index.
            staged = {}
            for lane in lanes:
                claims = {identity: intervals for identity, intervals in self._lanes.get(lane, {}).items()
                          if identity not in touched}
                for identity, intervals in patch.items():
                    selected = tuple(i for i in intervals if i.lane == lane)
                    if selected:
                        claims[identity] = selected
                staged[lane] = (claims, *_sweep(lane, claims))
            return OccupancyChange(self._owner, self._revision, tuple(patch.items()), deleted,
                                   tuple((lane, tuple(claims.items()), rows, total)
                                         for lane, (claims, rows, total) in staged.items()))

    def _require_change(self, change):
        if change.owner is not self._owner or change.revision != self._revision:
            raise ValueError('Occupancy change is stale or belongs to another index')

    def prepare_complete(self, strands, *, expected_revision):
        """Migration adapter: establish exact writes from a complete candidate.

        Projection comparison is O(all domains), but interval sweeps are scoped.
        Command-owned deltas should use prepare directly once qualified.
        """
        with self._lock:
            seen, replacements = set(), []
            for strand in strands:
                if strand.id in seen:
                    raise ValueError('Duplicate strand identity')
                seen.add(strand.id)
                if self._strands.get(strand.id) != project(strand):
                    replacements.append(strand)
            return self.prepare(replacements, self._strands.keys() - seen,
                                expected_revision=expected_revision)

    def preview_conflicts(self, change, *, limit=20):
        """Read staged validation before authoring commit; rejection discards it."""
        with self._lock:
            self._require_change(change)
            affected = {lane for lane, *_ in change.lanes}
            total = self._total
            rows = []
            for lane, _claims, conflicts, count in change.lanes:
                total += count - self._conflicts.get(lane, ((), 0))[1]
                rows.extend(c.as_dict() for c in conflicts[:max(0, limit - len(rows))])
            if len(rows) < limit:
                for lane, (conflicts, _count) in self._conflicts.items():
                    if lane not in affected:
                        rows.extend(c.as_dict() for c in conflicts[:max(0, limit - len(rows))])
                    if len(rows) >= limit:
                        break
            return rows, total

    def commit(self, change):
        """Adopt staged evidence only with its matching successful transaction."""
        with self._lock:
            self._require_change(change)
            for lane, entries, rows, total in change.lanes:
                claims = dict(entries)
                old = self._conflicts.pop(lane, ((), 0))
                self._total += total - old[1]
                if rows:
                    self._conflicts[lane] = (rows, total)
                if claims:
                    self._lanes[lane] = claims
                else:
                    self._lanes.pop(lane, None)
            for identity in change.removed:
                del self._strands[identity]
            self._strands.update(change.replacements)
            self._revision += 1
            return Dependencies(writes=frozenset(
                {Resource('strand', identity) for identity, _ in change.replacements}
                | {Resource('strand', identity) for identity in change.removed}
                | {occupancy_resource(lane) for lane, *_ in change.lanes}))

    def update(self, replacements, removed=(), *, expected_revision):
        """Convenience for already committed changes under a single owner lock."""
        with self._lock:
            return self.commit(self.prepare(replacements, removed, expected_revision=expected_revision))

    def conflicts(self, *, limit=20):
        with self._lock:
            rows = []
            # Only lanes with actual errors are visited, not the whole index.
            for conflicts, _total in self._conflicts.values():
                for row in conflicts:
                    if len(rows) >= limit:
                        return rows, self._total
                    rows.append(row.as_dict())
            return rows, self._total
