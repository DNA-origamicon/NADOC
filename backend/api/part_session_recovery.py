"""Reconcile recovery handles without choosing edits by filesystem timestamp."""
from collections import defaultdict

from backend.core.models import Design
from backend.core.design_loadouts import decode_snapshot
from backend.core.project_revisions import ProjectRevisionStore


def content(design):
    return design.model_copy(update={'loadouts': [], 'active_loadout_id': None,
                                     'last_editable_loadout_id': None})


def saved_ancestor(design, current, store):
    """Every branch and the live content must be an exact saved ancestor."""
    if {b.id for b in design.loadouts} != {b.id for b in current.loadouts}:
        return False
    if not design.loadouts:
        return design == current
    for branch in design.loadouts:
        target = next(b for b in current.loadouts if b.id == branch.id)
        revision = target.head_revision_id
        seen = set()
        while revision and revision != branch.head_revision_id and revision not in seen:
            seen.add(revision)
            revision = store.read_revision(design.id, revision).parent_revision_id
        if not revision or revision != branch.head_revision_id:
            return False
        saved = store.load_design(design.id, revision)
        if content(decode_snapshot(branch.design_snapshot_gz_b64)) != saved:
            return False
        if branch.id == design.active_loadout_id and content(design) != saved:
            return False
    return True


def observed_saved_file(design, known_heads, store):
    """A session save cursor permits Undo, but only for exact saved content."""
    try:
        return (bool(design.loadouts)
                and all(branch.head_revision_id in known_heads.get(branch.id, ())
                        for branch in design.loadouts)
                and saved_ancestor(design, design, store))
    except (OSError, ValueError):
        return False


def reconcile(candidates, workspace, *, authoritative_ids=(), observed_heads=None):
    """Return one selected value per identity, or an explicit recovery conflict.

    Old cache bytes remain untouched. Only exact saved ancestors can be replaced
    automatically. Unknown unsaved alternatives never become independent editors.
    """
    groups = defaultdict(list)
    for doc, design in candidates.items():
        groups[design.id].append((doc, design))
    resolved, conflicts = {}, {}
    store = ProjectRevisionStore(workspace)
    for identity, entries in groups.items():
        alternatives = []
        for _, design in entries:
            if not any(design == other for other in alternatives):
                alternatives.append(design)
        # A saved portable document includes all loadouts and document operations.
        paths = {d.metadata.identity_last_known_path for _, d in entries}
        known_heads = defaultdict(set)
        if identity in authoritative_ids:
            for doc, _ in entries:
                for branch, heads in (observed_heads or {}).get(doc, {}).get(identity, {}).items():
                    known_heads[branch].update(heads)
        for path in paths - {None, ''}:
            try:
                from backend.core.workspace import safe_workspace_path
                file = safe_workspace_path(path, workspace)
                saved = Design.from_json(file.read_text(encoding='utf-8'))
                if saved.id == identity and not any(saved == other for other in alternatives):
                    # The owner outranks stale per-window caches, not external
                    # publications. Only its observed saves can be ignored for
                    # an intentional unsaved Undo across a saved revision.
                    if observed_saved_file(saved, known_heads, store):
                        continue
                    alternatives.append(saved)
            except (OSError, ValueError):
                continue
        winners = []
        for target in alternatives:
            try:
                if all(other == target or saved_ancestor(other, target, store)
                       for other in alternatives):
                    winners.append(target)
            except (OSError, ValueError):
                continue
        if len(winners) == 1:
            resolved.update({doc: winners[0] for doc, _ in entries})
        else:
            for doc, _ in entries:
                conflicts[doc] = {'code': 'part_recovery_conflict', 'design_id': identity,
                    'documents': [key for key, _ in entries],
                    'detail': 'Conflicting unsaved part recovery states were preserved. Resolve them before editing this part.'}
    return resolved, conflicts
