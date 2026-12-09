"""Retain one independently replayed prefix for an explicit history edit.

No saved output is read, and no state is cached between revisions or requests.
The prefix's recovery bytes are re-encoded while source verification executes it.
Keep the state before the selected top-level entry and, only for child input
binding, the state after its earlier siblings. Both are request-local and bounded
by the existing source/capture admission; neither becomes saved authority.
"""

from time import monotonic
from backend.api import state
from backend.core.design_diff import encode_child_diff
from backend.core.part_overlay_commands import KINDS as OVERLAY_KINDS
from backend.api.part_recovery_budget import RecoveryBudget


class ReplayPrefix:
    def __init__(self, source, count, *, budget=None, sub_index=None):
        self.source = source
        self.count = count
        self.log = []
        self.design = None
        self.child_index = 0
        self.children = []
        self.pre = None
        self.started = None
        self.budget = budget or RecoveryBudget()
        self.sub_index = sub_index
        self.selected_child_index = 0
        self.child_design = None
        self.position = None  # replay-cache chain position at self.design

    def resume(self, chain, executor):
        restored = chain.resume_before(executor, self.source, self.count)
        if restored is None:
            return None
        entries, commands, current = restored
        # Labels and recovery bodies remain presentation/recovery only. Native
        # state comes exclusively from the exact executed-command cache.
        self.log = list(self.source.feature_log[:entries])
        if entries == self.count:
            self.design = current.copy_with(feature_log=list(self.log)).model_copy(deep=True)
            self.position = chain.position()
        return current, commands

    def execute(self, executor, kind, current, params):
        if len(self.log) == self.count:
            if self.design is None:
                self.design = current.copy_with(
                    id=self.source.id, feature_log=list(self.log)
                ).model_copy(deep=True)
                chain = getattr(executor, "chain", None)
                self.position = chain.position() if chain is not None else None
            if self.sub_index is not None and self.child_design is None:
                if self.selected_child_index == self.sub_index:
                    # Reference context after earlier siblings, not a separately
                    # certified recipe or persisted construction authority.
                    self.child_design = current.copy_with(id=self.source.id,
                        feature_log=list(self.log)).model_copy(deep=True)
                self.selected_child_index += 1
            return executor(kind, current, params)
        entry = self.source.feature_log[len(self.log)]
        if entry.feature_type in OVERLAY_KINDS:
            updated = executor(kind, current, params)
            if kind == "deformation":
                entry = entry.model_copy(
                    update={"op_snapshot": updated.deformations[-1]}
                )
            self.log.append(entry)
            return updated
        if self.pre is None:
            self.pre = current.copy_with(id=self.source.id)
            self.started = monotonic()
        updated = executor(kind, current, params)
        if entry.feature_type == "routing-cluster":
            child = entry.children[self.child_index]
            a, r, m, size = (encode_child_diff(current, updated)
                              if self.count <= 8 and self.budget.limit else ("", "", "", 0))
            self.budget.charge(a, r, m)
            self.children.append(
                child.model_copy(
                    update={
                        "diff_added_b64": a,
                        "diff_removed_b64": r,
                        "diff_modified_b64": m,
                        "diff_size_bytes": size,
                    }
                )
            )
            self.child_index += 1
            if self.child_index < len(entry.children):
                return updated
            changes = {
                "children": self.children,
                "pre_state_gz_b64": "",
                "pre_state_size_bytes": 0,
                "diffs_evicted": False,
            }
        else:
            changes = {
                "design_snapshot_gz_b64": "",
                "snapshot_size_bytes": 0,
                "diff_added_b64": "",
                "diff_removed_ids": [],
                "diff_modified_b64": "",
                "pre_state_from_previous": False,
            }
        elapsed = monotonic() - self.started
        save = self.budget.checkpoint_due(elapsed, final=len(self.log) + 1 == self.count, detailed=self.count <= 8)
        pre, pre_size = state.encode_design_snapshot(self.pre) if save else ("", 0)
        post, size = state.encode_design_snapshot(updated.copy_with(id=self.source.id)) if save else ("", 0)
        self.budget.charge(pre, post)
        self.budget.costs[entry.id] = elapsed
        if entry.feature_type == "routing-cluster":
            changes.update(pre_state_gz_b64=pre, pre_state_size_bytes=pre_size,
                           diffs_evicted=self.count > 8 or not save)
        else:
            changes.update(design_snapshot_gz_b64=pre, snapshot_size_bytes=pre_size)
        self.log.append(
            entry.model_copy(
                update={
                    **changes,
                    "post_state_gz_b64": post,
                    "post_state_size_bytes": size,
                    "evicted": not save,
                }
            )
        )
        self.log = self.budget.retain(self.log)
        self.pre, self.children, self.child_index = None, [], 0
        return updated
