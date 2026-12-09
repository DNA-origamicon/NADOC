"""Incremental recipe replay: a bounded cache of executed command results (R1).

Replay is deterministic in its inputs: the explicit recipe root plus each
command's exact parameters. A *full key* hash-chains all of them, so a hit returns
exactly what re-execution would produce.

Bend/Twist edits are geometry-only. A ``deformation`` command changes only
``Design.deformations``, and the commands in ``DEFORMATION_INDEPENDENT`` neither
read deformations nor change them (they pass them through). For those commands a
second *topology key* chains every input except deformation commands. A topology
hit is the cached output with the current input's deformations substituted, which
is what re-execution would produce. Both invariants are asserted by
tests/test_part_replay_cache.py; add a kind to the set only with such a test.

Ordinary replay stores results taking at least ``MIN_CACHE_SECONDS``; document
preparation may also retain executed whole-feature boundaries for interactive
edits. Executed results are stored as private process-local bytes, avoiding a
large retained Python object graph and its edit-time garbage-collection pauses.
Each restore creates independent objects, so callers may mutate them freely.
The cache is process-local and
never persisted: it is an optimization, never an authority.
"""

from collections import OrderedDict
import hashlib
import json
import pickle
from threading import Lock
from time import monotonic

CACHE_VERSION = 1
MIN_CACHE_SECONDS = 0.02
MAX_ENTRIES = 32

DEFORMATION_INDEPENDENT = frozenset({
    "auto-scaffold-seamless", "auto-scaffold-seamed", "auto-scaffold-matched",
    "full-autostaple", "auto-break", "auto-merge", "auto-crossover",
})

_lock = Lock()
_entries = OrderedDict()
stats = {"full_hits": 0, "topology_hits": 0, "misses": 0, "stored": 0}


def _hash(*parts):
    encoded = json.dumps(parts, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(encoded).hexdigest()


def _get(key):
    with _lock:
        value = _entries.get(key)
        if value is not None:
            _entries.move_to_end(key)
        return value


def _put(key, value):
    with _lock:
        _entries[key] = value
        _entries.move_to_end(key)
        while len(_entries) > MAX_ENTRIES:
            _entries.popitem(last=False)


def clear():
    with _lock:
        _entries.clear()
        for name in stats:
            stats[name] = 0


class ReplayChain:
    """Sequential replay position. Call ``run`` once per command, in recipe order,
    always passing the previous result (or the root design first)."""

    def __init__(self, root=None, input_sources=None, *, position=None):
        if position is not None:
            self.full, self.topology = position
        else:
            seed = _hash("root", CACHE_VERSION,
                         root.model_dump(mode="json") if root is not None else None,
                         dict(input_sources or {}))
            self.full = self.topology = seed

    @classmethod
    def for_design(cls, design):
        return cls(design.recipe_root, design.input_sources)

    def position(self):
        return (self.full, self.topology)

    def remember(self, executor, result):
        """Retain an actually executed whole-feature boundary for later edits."""
        _put(('full', executor, self.full), pickle.dumps(result, protocol=pickle.HIGHEST_PROTOCOL))

    def _advance(self, kind, params):
        full = _hash(self.full, kind, params)
        topology = (self.topology if kind == "deformation" else
                    _hash(self.topology, kind, params) if kind in DEFORMATION_INDEPENDENT else
                    _hash("full", full))
        self.full, self.topology = full, topology

    def resume_before(self, executor, source, count):
        """Reuse the latest exact native output at a whole-feature boundary.

        Never decode recovery snapshots. The enclosing proof still compares the
        fully replayed tip to all current authoring fields. Executor identity
        prevents results from another implementation being treated as receipts.
        """
        from backend.core.part_history_proof import command_rows
        scan = ReplayChain.for_design(source)
        found, commands = None, 0
        for index, entry in enumerate(source.feature_log[:count]):
            part = source.model_copy(update={'feature_log': [entry]})
            for _, kind, params in command_rows(part, None):
                scan._advance(kind, params)
                commands += 1
            cached = _get(('full', executor, scan.full))
            if cached is not None:
                found = (index + 1, commands, scan.position(), cached)
        if found is None:
            return None
        entries, commands, position, cached = found
        self.full, self.topology = position
        # Only bytes produced above/by run() enter this private cache. Never
        # load serialized cache entries from a document, disk, or a request.
        return entries, commands, pickle.loads(cached).copy_with(id=source.id)

    def run(self, executor, kind, design, params):
        full = _hash(self.full, kind, params)
        if kind == "deformation":
            topology = self.topology  # writes deformations only
        elif kind in DEFORMATION_INDEPENDENT:
            topology = _hash(self.topology, kind, params)
        else:
            # Output topology may depend on deformation geometry from here on.
            topology = _hash("full", full)
        result = None
        cached = _get(("full", executor, full))
        if cached is not None:
            result = pickle.loads(cached)
            stats["full_hits"] += 1
        elif kind in DEFORMATION_INDEPENDENT and (cached := _get(("topology", executor, topology))) is not None:
            result = pickle.loads(cached).copy_with(
                deformations=[op.model_copy(deep=True) for op in design.deformations])
            stats["topology_hits"] += 1
        if result is not None:
            result = result.copy_with(id=design.id)
        else:
            started = monotonic()
            result = executor(kind, design, params)  # failures propagate, never cached
            stats["misses"] += 1
            if monotonic() - started >= MIN_CACHE_SECONDS:
                stored = pickle.dumps(result, protocol=pickle.HIGHEST_PROTOCOL)
                _put(("full", executor, full), stored)
                if kind in DEFORMATION_INDEPENDENT:
                    _put(("topology", executor, topology), stored)
                stats["stored"] += 1
        self.full, self.topology = full, topology
        return result

    def wrap(self, executor):
        """An ``executor(kind, design, params)`` that advances this chain."""
        def run(kind, design, params):
            return self.run(executor, kind, design, params)
        run.chain = self
        run.executor = executor
        return run
