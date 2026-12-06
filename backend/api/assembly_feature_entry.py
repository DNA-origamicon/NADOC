"""Build a complete assembly history entry without publishing or pushing undo."""
from datetime import datetime as _dt, timezone as _tz
from backend.api import assembly_state
from backend.core.models import SnapshotLogEntry


def record_result(pre_assembly, mutated, *, op_kind, label, params):
    from backend.api.assembly import _DIFF_SNAPSHOT_MIN_INSTANCES, _DIFF_SNAPSHOT_RATIO
    pre_n = len(pre_assembly.instances)
    post_n = len(mutated.instances)
    pre_inst_ids = {i.id for i in pre_assembly.instances}
    post_inst_ids = {i.id for i in mutated.instances}
    # ``symmetric_difference`` already counts both adds and removes, so
    # ``instance_churn`` IS |added| + |removed|.  An earlier version added
    # ``max(0, post_n - pre_n)`` on top, which double-counted adds and
    # cut the effective threshold to ~5% for pure-add ops.
    instance_churn = len(pre_inst_ids.symmetric_difference(post_inst_ids))
    use_diff = pre_n >= _DIFF_SNAPSHOT_MIN_INSTANCES and instance_churn <= max(
        1, int(_DIFF_SNAPSHOT_RATIO * max(pre_n, post_n))
    )

    timestamp = _dt.now(_tz.utc).isoformat()
    if use_diff:
        # Diff variant: skip the expensive pre-state gzip (recoverable via
        # inverse-diff applied to the post-state).  Still encode the full
        # post-state — keeps seek/revert paths reliable across multiple
        # scrubs without requiring a full chain-walk reconstruction.
        # Net win: ~50% of the per-mutation gzip cost is removed, scaling
        # linearly with assembly size.
        diff_fields = assembly_state.encode_diff_snapshot(pre_assembly, mutated)
        post_payload, post_size = assembly_state.encode_assembly_snapshot(mutated)
        entry = SnapshotLogEntry(
            op_kind=op_kind,
            label=label,
            timestamp=timestamp,
            params=params,
            post_state_gz_b64=post_payload,
            post_state_size_bytes=post_size,
            evicted=False,
            **diff_fields,
        )
    elif (
        getattr(pre_assembly, "feature_log_cursor", -1) == -1
        and len(mutated.feature_log) > 0
        and bool(mutated.feature_log[-1].post_state_gz_b64)
    ):
        # Skip-pre variant: previous entry's post == current pre by the
        # append-only invariant + cursor==-1 (no mid-seek mutation).  Save
        # the gzip of pre entirely; mark the entry so navigation routes
        # know to chain-walk to the prior post.
        post_payload, post_size = assembly_state.encode_assembly_snapshot(mutated)
        entry = SnapshotLogEntry(
            op_kind=op_kind,
            label=label,
            timestamp=timestamp,
            params=params,
            post_state_gz_b64=post_payload,
            post_state_size_bytes=post_size,
            pre_state_from_previous=True,
            evicted=False,
        )
    else:
        pre_payload, pre_size = assembly_state.encode_assembly_snapshot(pre_assembly)
        post_payload, post_size = assembly_state.encode_assembly_snapshot(mutated)
        entry = SnapshotLogEntry(
            op_kind=op_kind,
            label=label,
            timestamp=timestamp,
            params=params,
            design_snapshot_gz_b64=pre_payload,
            snapshot_size_bytes=pre_size,
            post_state_gz_b64=post_payload,
            post_state_size_bytes=post_size,
            evicted=False,
        )
    new_log = list(mutated.feature_log) + [entry]
    updated = mutated.model_copy(
        update={"feature_log": new_log, "feature_log_cursor": -1}
    )
    return updated
