"""Revision-owned validation evidence, without whole-model hashing or scans.

Callers must supply complete read sets, including index/bucket resources for
absence and spatial queries. Committed changes must include those index writes.
This store does not discover dependencies or authorize publication. Unknown
commands invalidate all evidence via an epoch. It is deliberately separate from
history replay: a cached local check is not proof of a complete construction.
"""
from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from uuid import uuid4

from backend.core.part_dependencies import Dependencies, Resource


@dataclass(frozen=True)
class CheckInput:
    owner: str
    revision: int
    epoch: int
    rule: str
    implementation: str
    subject: Resource
    versions: frozenset[tuple[Resource, int]]


@dataclass(frozen=True)
class CheckResult:
    inputs: CheckInput
    issues: tuple[str, ...]


class ValidationLedger:
    """One document/loadout lifetime; recreate on replacement or rule upgrade.

    advance costs O(writes); capture/reuse costs O(reads), independent of the
    number of unrelated resources. The optional capacity only evicts evidence;
    it never rejects editing. Callers recompute missing checks. A session owner
    must advance this ledger atomically with its successful native commit.
    """

    def __init__(self, revision: int, *, capacity: int = 4096):
        if type(revision) is not int or revision < 0 or type(capacity) is not int or capacity < 1:
            raise ValueError('Invalid ledger revision or cache capacity')
        self._owner = uuid4().hex
        self._revision = revision
        self._epoch = 0
        self._versions: dict[Resource, int] = {}
        self._results = OrderedDict()
        self._capacity = capacity
        self._lock = RLock()

    @property
    def revision(self):
        with self._lock:
            return self._revision

    def invalidate(self):
        """Retire outstanding evidence, including work holding this old ledger."""
        with self._lock:
            self._epoch += 1

    def capture(self, rule: str, implementation: str, subject: Resource,
                reads: frozenset[Resource]) -> CheckInput:
        if not rule or not implementation:
            raise ValueError('Checks require rule and implementation identities')
        with self._lock:
            return CheckInput(self._owner, self._revision, self._epoch, rule,
                              implementation, subject,
                              frozenset((r, self._versions.get(r, 0)) for r in reads))

    def _current(self, inputs):
        return (inputs.owner == self._owner and inputs.epoch == self._epoch
                and inputs.revision <= self._revision
                and all(self._versions.get(r, 0) == v for r, v in inputs.versions))

    def advance(self, expected_revision: int, revision: int, changes: Dependencies):
        with self._lock:
            if (type(expected_revision) is not int or type(revision) is not int
                    or expected_revision != self._revision or revision != expected_revision + 1):
                raise ValueError('Validation ledger revision mismatch')
            if not changes.known or changes.barrier:
                self._epoch += 1
            for resource in changes.writes:
                # Retain tombstones: delete/recreate must not restore an old version.
                self._versions[resource] = self._versions.get(resource, 0) + 1
            self._revision = revision

    def publish(self, inputs: CheckInput, issues: tuple[str, ...]) -> bool:
        """Accept background evidence only while every captured input is current."""
        if not isinstance(issues, tuple) or any(not isinstance(i, str) for i in issues):
            raise ValueError('Validation issues must be immutable strings')
        with self._lock:
            if not self._current(inputs):
                return False
            key = (inputs.rule, inputs.subject)
            self._results[key] = CheckResult(inputs, issues)
            self._results.move_to_end(key)
            while len(self._results) > self._capacity:
                self._results.popitem(last=False)
            return True

    def reuse(self, inputs: CheckInput) -> CheckResult | None:
        """Use a freshly captured input set; changed rules/read sets cannot hit."""
        with self._lock:
            if not self._current(inputs):
                return None
            key = (inputs.rule, inputs.subject)
            result = self._results.get(key)
            if (result is None or not self._current(result.inputs)
                    or result.inputs.implementation != inputs.implementation
                    or result.inputs.versions != inputs.versions):
                return None
            self._results.move_to_end(key)
            return result
