"""Disposable recovery bodies; construction commands and inputs are never evicted.

The byte allowance measures encoded storage only. Worker deadlines, transport
limits and process memory controls are independent. Retention is copy-on-write
so an undo state or another loadout never loses its recovery bodies.
"""
import os

from backend.core.part_recovery_storage import MAX_RECOVERY_BYTES, RECOVERY_PAYLOAD_FIELDS


def cache_limit():
    value = os.environ.get('NADOC_RECOVERY_CACHE_BYTES')
    return MAX_RECOVERY_BYTES if value is None else max(0, int(value))


def payload_size(entry):
    return sum(len(value) * (1 if value.isascii() else 4)
               for row in [entry, *getattr(entry, 'children', [])]
               for key in RECOVERY_PAYLOAD_FIELDS
               if isinstance((value := getattr(row, key, None)), str))


def without_recovery(entry):
    fields = type(entry).model_fields
    changes = {key: '' for key in RECOVERY_PAYLOAD_FIELDS if key in fields}
    changes.update({key: 0 for key in ('snapshot_size_bytes', 'post_state_size_bytes',
                                    'pre_state_size_bytes', 'diff_size_bytes') if key in fields})
    changes.update({key: True for key in ('evicted', 'diffs_evicted') if key in fields})
    if 'pre_state_from_previous' in fields:
        changes['pre_state_from_previous'] = False
    if 'diff_removed_ids' in fields:
        changes['diff_removed_ids'] = []
    if 'children' in fields:
        changes['children'] = [without_recovery(child) for child in entry.children]
    return entry.model_copy(update=changes)


def compact(entries, *, limit=None, costs=None):
    """Keep the latest checkpoint first, then costly checkpoints, then recent ones.

    A whole row (including routing children) is the eviction unit. An oversized
    row is skipped, never a reason to reject construction. `costs` is request-
    local measured execution time, not persisted or trusted proof metadata.
    """
    remaining = cache_limit() if limit is None else max(0, limit)
    costs = costs or {}
    sizes = [payload_size(entry) for entry in entries]
    if sum(sizes) <= remaining:
        return list(entries)
    candidates = [i for i, size in enumerate(sizes) if size]
    latest = candidates[-1] if candidates else -1
    order = sorted(candidates, key=lambda i: (i == latest, costs.get(entries[i].id, 0), i), reverse=True)
    keep = set()
    for i in order:
        if sizes[i] <= remaining:
            keep.add(i)
            remaining -= sizes[i]
    return [entry if not sizes[i] or i in keep else without_recovery(entry)
            for i, entry in enumerate(entries)]


def replayable(design):
    """Conservative capability check, not a certification or a replay."""
    if design.recipe_root is None or design.recipe_root.version != 1:
        return False
    from backend.api.part_group_recovery import _has_organization
    if _has_organization(design.feature_log):
        return False
    from backend.api.part_proof_commands import dependencies
    from backend.core.part_history_proof import command_rows
    try:
        return all(dependencies(kind, params).known for _, kind, params in command_rows(design, 4000))
    except (ValueError, KeyError, TypeError):
        return False


def compact_design(design, *, limit=None):
    # Legacy recovery may be the only route to a historical state. Never evict
    # it merely because a recipe root happens to exist.
    allowed = cache_limit() if limit is None else limit
    if sum(map(payload_size, design.feature_log)) <= allowed or not replayable(design):
        return design
    return design.copy_with(feature_log=compact(design.feature_log, limit=limit))
