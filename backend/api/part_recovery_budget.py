"""Optional encoded checkpoint retention, independent of execution admission.

`charge` records encoding work for callers/benchmarks; it never rejects a valid
recipe. Call `retain` before returning a newly built history. Limits on actual
execution, input/output transport and process memory remain with their owners.
"""
from backend.core.part_recovery_storage import (
    MAX_RECOVERY_BYTES as MAX_RECOVERY_BYTES,
    retained_recovery_bytes as retained_recovery_bytes,
)
import os
from backend.core.part_recovery_checkpoints import compact


class RecoveryBudget:
    def __init__(self, limit=None):
        self.limit = max(0, int(os.environ.get("NADOC_RECOVERY_CACHE_BYTES", MAX_RECOVERY_BYTES))) if limit is None else max(0, limit)
        self.remaining = self.limit
        self.encoded_bytes = 0
        self.costs = {}
        self.elapsed = 0.0
        self.steps = 0

    def charge(self, *payloads):
        self.encoded_bytes += sum(len(payload) for payload in payloads)

    def retain(self, entries):
        from backend.core.part_recovery_checkpoints import payload_size
        result = compact(entries, limit=self.limit, costs=self.costs)
        self.remaining = self.limit - sum(map(payload_size, result))
        return result

    def checkpoint_due(self, elapsed, *, final=False, detailed=False):
        """Checkpoint after 100 ms of replay work or 16 rows, and at the tip.

        Small recipes retain detailed recovery. The interval is a navigation
        latency target, not a wall-clock guarantee or an execution deadline.
        """
        self.elapsed += elapsed
        self.steps += 1
        due = detailed or final or self.elapsed >= 0.1 or self.steps >= 16
        if due:
            self.elapsed, self.steps = 0.0, 0
        return due and self.limit > 0
