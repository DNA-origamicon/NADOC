"""Read-only, historical loop/skip output inspection; never publish or seek live state."""

from fastapi import HTTPException


def feature_marks(design, index, seek):
    if index < 0 or index >= len(design.feature_log):
        raise HTTPException(404, 'Feature not found.')
    entry = design.feature_log[index]
    if getattr(entry, 'op_kind', None) != 'apply-loop-skips':
        raise HTTPException(422, 'Select an Add loops/skips feature.')
    if entry.suppressed:
        return []
    if design.recipe_root is None and (entry.evicted or not entry.design_snapshot_gz_b64
                                       or not entry.post_state_gz_b64):
        raise HTTPException(409, 'This legacy feature has no recoverable before/after history for its loops/skips.')
    # Native replay and retained legacy recovery use the same navigation path.
    # Never infer a historical output from the current helix's marks or totals.
    before = seek(design, index - 1 if index else -2)
    after = seek(design, index)
    previous = {(h.id, m.bp_index): m.delta for h in before.helices for m in h.loop_skips}
    return [dict(kind='feature-loop-skip', helixId=h.id, bpIndex=m.bp_index, delta=m.delta)
            for h in after.helices for m in h.loop_skips
            if m.delta and previous.get((h.id, m.bp_index)) != m.delta]
