"""
API layer — active design state, keyed by document (multi-document, Phase 2).

Holds document handles bound to shared in-memory part sessions. The active
document for a request is resolved from :mod:`backend.api.doc_context` (set by
the DocContextMiddleware from the ``X-NADOC-Doc`` header / ``?doc=`` query).
Requests that name no document resolve to ``DEFAULT_DOC_ID`` — so single-document
clients, internal callers, and the entire test suite behave exactly as before.

All handles for one part share its Design, undo/redo stacks (up to MAX_UNDO_STEPS deep),
optional PDB atomistic model, and a monotonic revision counter.  The protein
library is intentionally PROCESS-GLOBAL (shared across documents) so an imported
PDB can be attached across designs.  All access is protected by a single lock.

Usage
-----
    from backend.api import state

    design = state.get_or_404()
    design, report = state.mutate_and_validate(lambda d: d.helices.append(h))
    design, report = state.undo()
    design, report = state.redo()
"""

from __future__ import annotations

import base64
import gzip
import threading
import sys
from collections import deque
from dataclasses import dataclass, field
from typing import Callable
from uuid import uuid4

from fastapi import HTTPException

from backend.api.doc_context import (
    current_request_revision as _doc_current_request_revision,
    current_request_feature_log_entry_id as _doc_current_request_feature_log_entry_id,
    get_current_doc,
    set_request_revision,
    set_request_feature_log_entry_id as set_request_feature_log_entry_id,
)
from backend.core.cluster_reconcile import (
    MutationReport,
    reconcile_cluster_membership,
)
from backend.core.models import (
    Design,
    MinorMutationLogEntry,
    MinorOpSubtype,
    ProteinAsset,
    SnapshotLogEntry,
    SnapshotOpKind,
)
from backend.core.lattice import retry_pending_ligations as _retry_pending_ligations
from backend.core.validator import ValidationReport, validate_design
from backend.api.part_immutable_revision import StrictPartRevision
from backend.api.part_immutable_storage import (
    content_metadata as _content_metadata, is_immutable as _is_immutable,
    mutable_design as _mutable_design,
)
from backend.api.part_group_organization_gate import require_live_design as _require_live_design

def _snapshot_copy(design: Design, *, atom_copies=None, model_copies=None) -> Design:
    """Independent copy of ``design`` for the undo/redo stack and pre/post-mutation
    diffing — semantically identical to ``design.model_copy(deep=True)`` but ~2-3x
    faster on a large design.

    ``model_copy(deep=True)`` falls back to Python's generic ``copy.deepcopy``, which
    recursively visits every nested object one at a time — 326k individual calls,
    measured as the dominant cost (~0.7s of a ~1s request) of a single strand-end
    resize on a 71-helix/449-strand/109-entry-history design. Round-tripping through
    Pydantic's Rust-backed dump/validate does the same structural copy far faster.
    Every mutation helper below takes this snapshot at least once per edit.

    Frame authoring can temporarily hold references to clusters being replaced;
    use a deep copy in that case so snapshotting does not rerun import validation.
    Designs without lattice frames retain the optimized dump/validate path.
    """
    # Frame authoring may hold intermediate references while clusters are replaced.
    # Snapshot those values without rerunning document-load validators.
    _mutable_design(design)
    if atom_copies is not None or model_copies is not None:
        from backend.core.part_capture_copy import copy_complete_design
        return copy_complete_design(design, atom_copies, model_copies)
    if design.lattice_frames:
        return design.model_copy(deep=True)
    return Design.model_validate(design.model_dump())


MAX_UNDO_STEPS = 50


def current_request_revision() -> int | None:
    """Current request revision, re-exported for backend.api.crud."""

    return _doc_current_request_revision()


def current_request_feature_log_entry_id() -> str | None:
    """Id of the feature-log entry the current request's mutation just
    created, or None. Re-exported for backend.api.crud."""

    return _doc_current_request_feature_log_entry_id()


@dataclass
class _DesignSession:
    """Per-document design state: the active design + its undo/redo + extras."""

    design: Design | StrictPartRevision | None = None
    history: deque = field(default_factory=lambda: deque(maxlen=MAX_UNDO_STEPS))
    redo: deque = field(default_factory=lambda: deque(maxlen=MAX_UNDO_STEPS))
    # Optional pre-built atomistic model from PDB import (per document).
    pdb_atomistic: object | None = None
    # Monotonic counter bumped on every reassignment of this doc's design. The
    # session-cache flush thread reads it to skip serializing unchanged docs.
    revision: int = 0
    workspace_save_checkpoint: dict | None = None
    # Persistence cursors belong to the document session, not undoable content.
    workspace_heads: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    # Host lifetime only: never persisted on Design, restored from a file or
    # included in undo. A recreated session cannot revive an old job's permit.
    identity: str = field(default_factory=lambda: str(uuid4()))
    transient: bool = False
    # Disposable runtime evidence, never serialized or restored through Undo.
    validation_ledger: object | None = None
    occupancy_evidence: object | None = None
    display_transition: object | None = None


_lock = threading.Lock()
_sessions: dict[str, _DesignSession] = {}
_recovery_conflicts: dict[str, dict] = {}


def _require_compatibility_write(operation, *, doc_id=None):
    """Lock-owned guard shared by facades and direct recording primitives."""
    from backend.api.part_publication_policy import require_compatibility
    from backend.api.assembly_edit_context import require_editable
    selected = get_current_doc() if doc_id is None else doc_id
    require_editable(operation, selected)
    configuration = require_compatibility(selected, operation)
    session = _sessions.get(selected)
    _require_live_design(None if session is None else session.design, lifecycle=operation)
    return configuration


def configure_part_publication_policy(configuration):
    from backend.api.part_publication_host import configure
    return configure(configuration)


def part_publication_policy():
    from backend.api.part_publication_host import current_policy
    return current_policy()


def require_compatibility_write(operation, *, doc_id=None):
    from backend.api.part_publication_host import require_compatibility
    return require_compatibility(operation, doc_id=doc_id)


def create_empty_part(name="Untitled", lattice_type="HONEYCOMB"):
    from backend.api.part_publication_host import create_empty_part as create
    return create(name, lattice_type)


def _bump_revision(s: "_DesignSession", *, validation_changes=None) -> None:
    """Increment a session's revision and record it for the current request.

    The per-request value (read by ``_design_response`` via
    ``current_request_revision``) is captured ATOMICALLY here under the lock, so
    a concurrent mutation moving ``s.revision`` on can't make the response stamp
    the wrong revision. The contextvar lives in :mod:`doc_context` and is reset
    to None per request by its middleware, so a read-only request never inherits
    a prior mutation's value. Lets the client drop out-of-order/stale design
    responses (rapid edits where freshly-added nicks "disappear" a moment later).
    """
    from backend.api.part_validation_state import advance
    advance(s, s.revision + 1, validation_changes)
    s.revision += 1
    set_request_revision(s.revision)


# Session-level protein library, keyed by asset id.  PROCESS-GLOBAL (shared
# across documents) — an imported PDB can be attached across designs.  Persisted
# copies live on the Design/Assembly that reference them.
_protein_library: dict[str, ProteinAsset] = {}


def _session() -> _DesignSession:
    """Return the current request's document session, creating it lazily.

    MUST be called while holding ``_lock``.
    """
    doc = get_current_doc()
    if doc in _recovery_conflicts:
        raise HTTPException(409, detail=_recovery_conflicts[doc])
    s = _sessions.get(doc)
    if s is None:
        s = _DesignSession()
        _sessions[doc] = s
    return s


def _session_for_identity(expected_identity):
    """A trusted capture/publication guard must not recreate a closed session."""
    if expected_identity is None:
        return _session()
    session = _sessions.get(get_current_doc())
    if session is None or session.identity != expected_identity:
        raise HTTPException(409, detail={"code": "source_changed",
            "detail": "The document session changed before evaluation capture or publication"})
    return session


# ── Document registry helpers (multi-document) ───────────────────────────────


def list_doc_ids() -> list[str]:
    """Doc ids that currently hold a design."""
    with _lock:
        return [doc for doc, s in _sessions.items() if s.design is not None and not s.transient]


def create_transient_session(doc_id: str) -> None:
    """Trusted calculation/build scope, never an editable persisted part owner."""
    with _lock:
        if doc_id in _sessions:
            raise ValueError('Calculation document already exists')
        _sessions[doc_id] = _DesignSession(transient=True)


def peek_design(doc_id: str) -> Design | None:
    """The design for a specific doc id without touching the ContextVar."""
    with _lock:
        s = _sessions.get(doc_id)
        return _mutable_design(s.design) if s else None


def design_metadata_for_doc(doc_id: str) -> dict | None:
    """Owned scalar metadata; never decode immutable content or expose a model."""
    with _lock:
        session = _sessions.get(doc_id)
        return _content_metadata(None if session is None else session.design)


def drop_doc(doc_id: str) -> bool:
    """Forget a document's design session entirely. Returns True if it existed.

    Does NOT touch the shared protein library (other open docs may use it).
    """
    from backend.api.corner_background import cancel_document
    cancel_document(doc_id)
    with _lock:
        from backend.api.assembly_edit_context import retire_document
        retire_document(doc_id)
        return _sessions.pop(doc_id, None) is not None


def restore_doc_design(doc_id: str, design: Design) -> None:
    """Load a design into a specific doc's session (startup recovery).

    No undo history is created — the cached design was already a live, fully
    post-processed design.
    """
    with _lock:
        _require_compatibility_write("restore_doc_design", doc_id=doc_id)
        _require_live_design(design, lifecycle="restore_doc_design")
        from backend.api.shared_part_sessions import bind
        s, created = bind(sys.modules[__name__], doc_id, design)
        if created:
            _bump_revision(s)


def revision_map() -> dict[str, int]:
    """``{doc_id: revision}`` for every design session (cheap; for the cache)."""
    with _lock:
        return {doc: s.revision for doc, s in _sessions.items() if not s.transient}


def copy_doc_for_persist(doc_id: str) -> tuple[Design | None, int]:
    """``(deep_copy_of_doc_design_or_None, revision)`` for one doc, under lock.

    Lets the session-cache flush thread serialize a stable snapshot OUTSIDE the
    lock without racing an in-place mutation.
    """
    with _lock:
        s = _sessions.get(doc_id)
        if s is None:
            return None, 0
        design = _mutable_design(s.design)
        snap = _snapshot_copy(design) if design is not None else None
        return snap, s.revision


# ── Current-document accessors ───────────────────────────────────────────────


def get_design() -> Design | None:
    with _lock:
        return _mutable_design(_session().design)


def get_design_with_revision() -> tuple[Design | None, int]:
    """Current design reference and revision captured under the same lock.

    Read-only caches may do expensive derived work outside the state lock, then compare
    this pair again before publishing it.  The object identity distinguishes a newly
    opened session whose revision counter happens to match the previous session's.
    """
    with _lock:
        s = _session()
        return _mutable_design(s.design), s.revision


def capture_design_for_verification(*, preserve_entry_types=False):
    """Explicit audit only: isolate mutable state and capture its revision."""
    with _lock:
        s = _session()
        if s.design is None:
            raise HTTPException(404, detail="No active design.")
        _mutable_design(s.design)
        from backend.core.part_verification_capture import capture
        return s.design, capture(s.design, preserve_entry_types=preserve_entry_types), s.revision


def capture_design_for_evaluation(request, *, include_session_identity=False, include_admission=False,
                                  expected_source=None, expected_session_identity=None,
                                  expected_policy_generation=None):
    """Explicit job capture with optional trusted host guards checked before copy.

    Immutable content is retained under the lock and prepared privately, then
    rechecked before admission. Mutable content retains its locked capture. The
    optional identity binds that same session; trusted guards are not client input.
    """
    from backend.api.part_evaluation import EvaluationRequest
    from backend.api.part_evaluation_capture import capture_for_evaluation
    from backend.api.part_publication_policy import require_evaluation, resolve

    request = request if isinstance(request, EvaluationRequest) else EvaluationRequest.model_validate(request)
    request_digest = None
    if include_admission:
        from backend.core.part_history_proof import digest
        from backend.core.part_operation_input import validate_operation_input
        definition = request.model_dump(mode="json")
        try:
            validate_operation_input(definition)
        except ValueError as error:
            raise HTTPException(422, detail={"code": "invalid_evaluation_input", "detail": str(error)}) from error
        request_digest = digest(definition)

    # Empty scalar destinations carry no source values. Read only a bounded
    # allocation hint, allocate outside the document lock, then capture the
    # authoritative current source below with every existing guard and budget.
    from backend.core.part_capture_copy import allocate_atom_copies
    from backend.core.part_model_copy import model_copy_hint, allocate_model_copies
    with _lock:
        hint = _sessions.get(get_current_doc())
        particles = hint.design.nanoparticles[:1] if hint and type(hint.design) is Design else ()
        atom_count = sum(min(len(p.coating.protein.atoms), 4100) for p in particles if p.coating is not None)
        model_counts = model_copy_hint(hint.design) if hint and type(hint.design) is Design else {}
    atom_copies = allocate_atom_copies(atom_count) if atom_count else None
    model_copies = allocate_model_copies(model_counts) if any(model_counts.values()) else None

    with _lock:
        if expected_policy_generation is not None and (
                type(expected_policy_generation) is not int
                or resolve(get_current_doc()).generation != expected_policy_generation):
            raise HTTPException(409, detail={"code": "policy_changed",
                "detail": "Host construction policy changed before evaluation admission"})
        configuration = require_evaluation(get_current_doc(), request.operation)
        s = _session_for_identity(expected_session_identity)
        if s.design is None:
            raise HTTPException(404, detail="No active design.")
        if expected_source is not None and s.design is not expected_source:
            raise HTTPException(409, detail={"code": "source_changed",
                "detail": "The document session or source changed before evaluation capture"})
        if _is_immutable(s.design):
            from backend.api.part_immutable_evaluation import check_request

            check_request(s.design, request, s.revision, configuration)
            source, revision = s.design, s.revision
            doc_id, generation = get_current_doc(), configuration.generation
        else:
            from backend.api.attachment_capture import prepared_for_request
            captured = prepared_for_request(s, request, doc_id=get_current_doc(),
                                            policy_generation=configuration.generation)
            if captured is None:
                captured = capture_for_evaluation(s.design, request=request, revision=s.revision,
                    **({'model_copies': model_copies} if model_copies is not None else {}),
                    **({'atom_copies': atom_copies} if atom_copies is not None else {}))
            result = (s.design, captured, s.revision)
            if include_admission:
                from backend.api.part_publication_permit import admit_evaluation
                admission = admit_evaluation(get_current_doc(), s, operation=request.operation, request_sha256=request_digest)
                return (*result, s.identity, admission)
            return (*result, s.identity) if include_session_identity else result

    from backend.api.part_immutable_evaluation import capture_reserved

    return capture_reserved(doc_id, s, source, revision, generation, request, request_digest,
        include_session_identity=include_session_identity, include_admission=include_admission)


def get_repair_draft():
    """Read the bounded proposal independently of geometry and replay."""
    from backend.api.part_repair_drafts import inspect_draft
    return inspect_draft()


def mutate_repair_draft(request):
    """Publish repair metadata without a geometry snapshot or feature row."""
    require_compatibility_write("repair_draft")
    from backend.api.part_repair_drafts import mutate_draft
    return mutate_draft(request)


def evaluate_repair_draft(request):
    """Start the existing repair job for an explicitly selected saved proposal."""
    require_compatibility_write("repair_draft_evaluation")
    from backend.api.part_repair_draft_evaluation import start_draft_evaluation
    return start_draft_evaluation(request)


def inspect_repair_draft_source(request):
    """Read the exact old-byte receipt for a named published/proposed input."""
    from backend.api.part_repair_source_host import inspect_source
    return inspect_source(request)


async def stage_repair_draft_source(request):
    """Acquire bounded original bytes and publish one source metadata revision."""
    require_compatibility_write("repair_source_upload")
    from backend.api.part_repair_source_transport import upload_source
    return await upload_source(request)


def verification_source_matches(doc_id, source, revision, *, blocking=True, expected_session_identity=None,
                                expected_policy_generation=None):
    """Return None for a busy nonblocking probe; never treat it as a match."""
    if not _lock.acquire(blocking=blocking):
        return None
    try:
        session = _sessions.get(doc_id)
        from backend.api.part_publication_policy import resolve
        return (session is not None and session.design is source and session.revision == revision
                and (expected_session_identity is None or session.identity == expected_session_identity)
                and (expected_policy_generation is None or resolve(doc_id).generation == expected_policy_generation))
    finally:
        _lock.release()


def evaluation_session_matches(doc_id, identity, *, blocking=True, expected_policy_generation=None):
    """Check an old job's session even after its successful source replacement."""
    if not _lock.acquire(blocking=blocking):
        return None
    try:
        session = _sessions.get(doc_id)
        from backend.api.part_publication_policy import resolve
        return (type(identity) is str and bool(identity) and session is not None and session.identity == identity
                and (expected_policy_generation is None or resolve(doc_id).generation == expected_policy_generation))
    finally:
        _lock.release()


def has_design_unlocked() -> bool:
    """Whether the current doc holds a design, WITHOUT taking ``_lock``.

    For the liveness probe (``GET /health``) only: it must never block behind a
    long mutation holding ``_lock``, nor lazily create a session. Reads are
    GIL-atomic, so a benign race (seeing the pre/post-swap state) is acceptable
    for a status beacon.
    """
    s = _sessions.get(get_current_doc())
    return s is not None and s.design is not None


def revision() -> int:
    """Current document's change-counter."""
    with _lock:
        return _session().revision


def copy_for_persist() -> tuple[Design | None, int]:
    """``(deep copy of current doc's design or None, revision)`` under the lock."""
    with _lock:
        s = _session()
        design = _mutable_design(s.design)
        snap = _snapshot_copy(design) if design is not None else None
        return snap, s.revision


def copy_for_workspace_save() -> tuple[Design, int, dict[str, set[str]]]:
    """Snapshot edits and the branch heads this document has already observed."""
    with _lock:
        _require_compatibility_write("copy_for_workspace_save")
        s = _session()
        if s.design is None:
            raise HTTPException(404, detail="No active design.")
        design = _snapshot_copy(s.design)
        known: dict[str, set[str]] = {}
        # Include history for sessions opened before persistence cursors were
        # tracked separately. Undo/redo may restore an older embedded head.
        for candidate in (s.design, *s.history, *s.redo):
            if candidate.id != design.id:
                continue
            for loadout in candidate.loadouts:
                if loadout.head_revision_id:
                    known.setdefault(loadout.id, set()).add(loadout.head_revision_id)
        for (project_id, loadout_id), heads in s.workspace_heads.items():
            if project_id == design.id:
                known.setdefault(loadout_id, set()).update(heads)
        return design, s.revision, known


def workspace_save_checkpoint(path: str, file_stamp: tuple) -> dict | None:
    """An exact, already-persisted session revision; never a substitute for dirty saves."""
    with _lock:
        _require_compatibility_write("workspace_save_checkpoint")
        s = _session()
        cached = s.workspace_save_checkpoint
        if (not cached or s.design is None or cached["revision"] != s.revision
                or cached["design_id"] != s.design.id or cached["path"] != path
                or cached["file_stamp"] != file_stamp):
            return None
        return dict(cached)


def acknowledge_workspace_save(before: Design, saved: Design, revision: int, *, include_snapshot: bool = True, checkpoint: dict | None = None) -> Design | dict | None:
    """Advance save cursors without overwriting edits made during disk I/O."""
    with _lock:
        _require_compatibility_write("acknowledge_workspace_save")
        _require_live_design(saved, lifecycle="acknowledge_workspace_save")
        s = _session()
        for loadout in saved.loadouts:
            if loadout.head_revision_id:
                s.workspace_heads.setdefault((saved.id, loadout.id), set()).add(loadout.head_revision_id)
        if s.design is None or s.design.id != before.id:
            return  # The user navigated to another document during the save.
        if saved.id != before.id:
            # Save As forks a project. Its undo stack must not carry snapshots
            # with the source file's identity and workspace path.
            from backend.api.shared_part_sessions import detach
            previous = s
            s = detach(sys.modules[__name__], get_current_doc())
            s.design = previous.design
        saved_current_revision = s.revision == revision
        if saved_current_revision:
            s.design = saved
        else:
            if not s.design.loadouts and saved.document_history and saved.loadouts:
                from backend.core.document_operations import initialize
                first = next(item for item in saved.loadouts if item.id == saved.active_loadout_id)
                s.design = initialize(s.design, identity=first.id, name=first.name)
            heads = {item.id: item for item in saved.loadouts}
            loadouts = [item.model_copy(update={"head_revision_id": heads[item.id].head_revision_id,
                                               "revision_records": heads[item.id].revision_records})
                        if item.id in heads else item for item in s.design.loadouts]
            updates = {"loadouts": loadouts or saved.loadouts}
            if not s.design.active_loadout_id:
                updates["active_loadout_id"] = saved.active_loadout_id
            if saved.id != before.id or saved.metadata != before.metadata:
                updates["id"] = saved.id
                updates["metadata"] = s.design.metadata.model_copy(update={
                    "identity_last_known_path": saved.metadata.identity_last_known_path,
                    "identity_confirmed_at": saved.metadata.identity_confirmed_at,
                })
            s.design = s.design.model_copy(update=updates)
        previous_revision = s.revision
        _bump_revision(s)
        if saved_current_revision and checkpoint is not None:
            s.workspace_save_checkpoint = {
                **checkpoint, "revision": s.revision, "design_id": saved.id,
                "heads": {item.id: item.head_revision_id for item in saved.loadouts},
            }
        # Pair the acknowledgement revision with the merged current content,
        # never the pre-I/O snapshot when a concurrent edit was preserved.
        return _snapshot_copy(s.design) if include_snapshot else {
            'design_id': s.design.id, 'previous_revision': previous_revision, 'revision': s.revision,
        }


def workspace_heads_for_doc(doc_id: str) -> dict[str, dict[str, list[str]]]:
    """Portable recovery metadata, kept outside undoable design snapshots."""
    with _lock:
        session = _sessions.get(doc_id)
        result: dict[str, dict[str, list[str]]] = {}
        if session is not None:
            for (project_id, loadout_id), heads in session.workspace_heads.items():
                result.setdefault(project_id, {})[loadout_id] = sorted(heads)
        return result


def restore_workspace_heads(doc_id: str, heads: dict[str, dict[str, list[str]]]) -> None:
    with _lock:
        _require_compatibility_write("restore_workspace_heads", doc_id=doc_id)
        session = _sessions.get(doc_id)
        if session is not None:
            for project_id, branches in heads.items():
                for loadout_id, revisions in branches.items():
                    session.workspace_heads.setdefault((project_id, loadout_id), set()).update(revisions)


def _assert_active_loadout_editable(
    current: Design | None, replacement: Design | None = None
) -> None:
    """Reject edits to a protected simulation loadout.

    The client responds to this machine-readable conflict by restoring the last
    editable loadout and retrying the original request. A different design id is
    file navigation rather than an edit and remains allowed.
    """
    if current is None or (replacement is not None and replacement.id != current.id):
        return
    active = next(
        (item for item in current.loadouts if item.id == current.active_loadout_id),
        None,
    )
    if active is not None and active.protected:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "protected_simulation_loadout",
                "message": "Simulation loadouts are read-only.",
            },
        )


def load_design(d: Design | None) -> Design | None:
    """Join the live part owner, or establish a new baseline, without an undo entry."""
    require_compatibility_write("load_design")
    _require_live_design(d, lifecycle="load_design")
    if d is not None and any(p.biotin_dna for p in d.nanoparticles):
        from backend.core.biotin_atomistic import prepare_biotin_display
        prepare_biotin_display(d)
    with _lock:
        _require_compatibility_write("load_design")
        _require_live_design(d, lifecycle="load_design")
        from backend.api.assembly_edit_context import retire_document
        retire_document(get_current_doc())
        from backend.api.shared_part_sessions import bind
        s, created = bind(sys.modules[__name__], get_current_doc(), d)
        if created:
            _bump_revision(s)
        else:
            set_request_revision(s.revision)
        return _mutable_design(s.design)


def set_design(d: Design | StrictPartRevision, *, expected_revision: int | None = None,
               expected_source: Design | StrictPartRevision | None = None,
               expected_session_identity: str | None = None, expected_policy_generation=None,
               publication_permit=None) -> int:
    # These empty scalar destinations contain no source data. Allocate them
    # before publication; the guarded live source is still copied under lock.
    from backend.core.part_capture_copy import allocate_atom_copies
    from backend.core.part_model_copy import model_copy_hint, allocate_model_copies
    atom_count, model_counts = 0, {}
    if type(expected_source) is Design:
        with _lock:
            particles = expected_source.nanoparticles[:1]
            atom_count = sum(min(len(p.coating.protein.atoms), 4100) for p in particles if p.coating is not None)
            model_counts = model_copy_hint(expected_source)
    atom_copies = allocate_atom_copies(atom_count) if atom_count else None
    model_copies = allocate_model_copies(model_counts) if any(model_counts.values()) else None
    with _lock:
        if publication_permit is None:
            _require_compatibility_write("set_design")
            _require_live_design(d)
        if expected_policy_generation is not None:
            from backend.api.part_publication_policy import resolve
            if resolve(get_current_doc()).generation != expected_policy_generation:
                raise HTTPException(409, detail={"code": "policy_changed", "detail": "Construction policy changed; evaluate again"})
        if publication_permit is not None and expected_session_identity is None:
            s = _sessions.get(get_current_doc())
            if s is None:
                raise HTTPException(409, detail={"code": "source_changed", "detail": "The publication session was closed"})
        else:
            s = _session_for_identity(expected_session_identity)
        if expected_revision is not None and s.revision != expected_revision:
            raise HTTPException(409, detail="Design changed while the feature operations were being prepared. Try again.")
        if expected_source is not None and s.design is not expected_source:
            raise HTTPException(409, detail="Design changed while the feature operations were being prepared. Try again.")
        from backend.api.shared_part_sessions import replacement_owner
        s = replacement_owner(sys.modules[__name__], get_current_doc(), s, d)
        if not (_is_immutable(s.design) or _is_immutable(d)):
            _assert_active_loadout_editable(s.design, d)
            _assert_photoproduct_dependencies(d)
        from backend.api.part_replacement_transaction import publish_replacement
        return publish_replacement(s, d, publication_permit=publication_permit,
                                   atom_copies=atom_copies, model_copies=model_copies)


def set_design_branch(d: Design, *, expected_revision: int | None = None,
                      expected_source: Design | None = None) -> None:
    """Navigate without adding an undo step or clearing the part-wide chain."""
    with _lock:
        _require_compatibility_write("set_design_branch")
        _require_live_design(d, lifecycle="set_design_branch")
        s = _session()
        if expected_revision is not None and s.revision != expected_revision:
            raise HTTPException(409, detail="Design changed during generation. Recalculate before generating.")
        if expected_source is not None and s.design is not expected_source:
            raise HTTPException(409, detail="Document changed while the branch operation was being prepared.")
        from backend.api.shared_part_sessions import replacement_owner
        s = replacement_owner(sys.modules[__name__], get_current_doc(), s, d)
        _assert_photoproduct_dependencies(d)
        # Navigation may inspect a legacy branch with orphan skips; it is not
        # authoring approval. Validation still fails, and edits must repair it.
        _assert_occupancy(d, s.design, check_skips=False)
        if s.design is None or s.design.id != d.id:
            s.workspace_heads.clear()
            s.history.clear()
            s.redo.clear()
        s.pdb_atomistic = None
        s.design = d
        _bump_revision(s)


def get_or_404() -> Design:
    with _lock:
        s = _session()
        if s.design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        return _mutable_design(s.design)


def undo_depth() -> int:
    """Current document's undo stack depth."""
    with _lock:
        return len(_session().history)


def redo_depth() -> int:
    """Current document's redo stack depth."""
    with _lock:
        return len(_session().redo)


def _assert_occupancy(design: Design | None, before: Design | None = None, *, check_skips=True,
                      occupancy_result=None) -> None:
    """Reject duplicate nucleotide ownership and skips without a DNA domain.

    Every helix position + bp + direction is one nucleotide of one strand. A
    design that already violates this (e.g. an old import) may be inspected,
    but an edit is accepted only if its complete result is collision-free.
    ``before`` remains an accepted argument for existing transaction callers;
    prior conflicts never grant permission to publish conflicting output.
    """
    if design is None:
        return
    if check_skips:
        from backend.core.skip_occupancy import empty_skip_sites
        sites = empty_skip_sites(design)
        if sites:
            raise HTTPException(422, detail={
                "code": "skip_on_empty_location",
                "message": "Every skip requires at least one scaffold or staple domain. Remove orphan skips before publishing this edit.",
                "sites": sites[:20], "count": len(sites),
            })
    from backend.core.occupancy import occupancy_conflicts

    conflicts, total = occupancy_result if occupancy_result is not None else occupancy_conflicts(design, limit=5)
    if not total:
        return
    raise HTTPException(
        status_code=409,
        detail={
            "code": "nucleotide_double_occupancy",
            "message": "This result would leave two bases in the same helix position, bp and direction. "
                       "Each slot can hold one base of one strand; all conflicts must be removed.",
            "conflicting_slots": total,
            "conflicts": conflicts,
        },
    )


def _assert_photoproduct_dependencies(design: Design | None) -> None:
    """Reject edits that make a canonical formed-product endpoint stale/non-T."""
    if design is None:
        return
    from backend.core.photoproducts import stale_photoproduct_ids

    stale = stale_photoproduct_ids(design)
    if stale:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "photoproduct_dependency",
                "message": "This edit would delete or change a formed TT-CPD endpoint. Remove the photoproduct first, then retry.",
                "photoproduct_ids": stale,
            },
        )


def mutate_and_validate(
    fn: Callable[[Design], None],
) -> tuple[Design, ValidationReport]:
    """Apply *fn* to the active design in-place under the lock, then validate.

    Pushes the pre-mutation snapshot onto the undo stack and clears redo.
    Returns (design, report).  Raises HTTP 404 if no active design.
    """
    with _lock:
        _require_compatibility_write("mutate_and_validate")
        s = _session()
        if s.design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        _assert_active_loadout_editable(s.design)
        before = _snapshot_copy(s.design)
        redo_before = deque(s.redo, maxlen=s.redo.maxlen)
        s.history.append(before)
        s.redo.clear()
        try:
            fn(s.design)
            _assert_photoproduct_dependencies(s.design)
            _assert_occupancy(s.design, before)
        except Exception:
            s.design = before
            s.history.pop()
            s.redo.extend(redo_before)
            raise
        report = validate_design(s.design)
        _bump_revision(s)
        return s.design, report


def mutate_display_metadata(fn: Callable[[Design], None]) -> tuple[Design, int]:
    """Apply a display-only mutation atomically without topology validation.

    Display metadata cannot invalidate the design, but it still has to advance
    the session revision. Otherwise an older in-flight design response can land
    after this mutation and erase the metadata in the browser.
    """
    with _lock:
        _require_compatibility_write("mutate_display_metadata")
        s = _session()
        if s.design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        _assert_active_loadout_editable(s.design)
        fn(s.design)
        _bump_revision(s)
        return s.design, s.revision


def mutate_with_reconcile(
    fn: Callable[[Design], MutationReport | None],
) -> tuple[Design, ValidationReport]:
    """Apply *fn* to the active design in-place, then reconcile cluster membership.

    The mutation function may return a ``MutationReport`` to hint at strand
    renames, new-helix parents, etc.  Returning ``None`` is fine — the
    reconciler falls back to bp-range overlap and lattice-neighbor heuristics.

    Pushes the pre-mutation snapshot onto the undo stack and clears redo,
    same as :func:`mutate_and_validate`.  Returns ``(design, report)``.
    Raises HTTP 404 if no active design.

    Use this for any topology mutation that may affect cluster scope:
    crossover/nick/ligation, autostaple/autobreak, end-extend, slice-plane
    extrude, overhang/linker creation, helix CRUD.

    Do NOT use this for routes that explicitly edit ``cluster_transforms``
    (cluster CRUD, feature-log replay, ``relax_overhang_connection``,
    importers).  Those keep :func:`mutate_and_validate`.
    """
    with _lock:
        _require_compatibility_write("mutate_with_reconcile")
        s = _session()
        if s.design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        _assert_active_loadout_editable(s.design)
        before = _snapshot_copy(s.design)
        redo_before = deque(s.redo, maxlen=s.redo.maxlen)
        s.history.append(before)
        s.redo.clear()
        try:
            report = fn(s.design)
            reconciled = reconcile_cluster_membership(before, s.design, report)
            s.design = _retry_pending_ligations(before, reconciled)
            _assert_photoproduct_dependencies(s.design)
            _assert_occupancy(s.design, before)
        except Exception:
            s.design = before
            s.history.pop()
            s.redo.extend(redo_before)
            raise
        validation = validate_design(s.design)
        _bump_revision(s)
        return s.design, validation


def replace_with_reconcile(
    new_design: Design,
    report: MutationReport | None = None,
) -> tuple[Design, ValidationReport]:
    """Replace the active design with ``new_design``, snapshot for undo, then reconcile.

    Use this for routes that build the post-mutation design immutably (via
    pure functions in ``backend.core.lattice``) and would otherwise call
    :func:`set_design` directly.

    Same cluster-reconciler semantics as :func:`mutate_with_reconcile`.
    """
    with _lock:
        _require_compatibility_write("replace_with_reconcile")
        s = _session()
        if s.design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        _assert_active_loadout_editable(s.design, new_design)
        before = _snapshot_copy(s.design)
        redo_before = deque(s.redo, maxlen=s.redo.maxlen)
        s.history.append(before)
        s.redo.clear()
        try:
            reconciled = reconcile_cluster_membership(before, new_design, report)
            s.design = _retry_pending_ligations(before, reconciled)
            _assert_photoproduct_dependencies(s.design)
            _assert_occupancy(s.design, before)
        except Exception:
            s.design = before
            s.history.pop()
            s.redo.extend(redo_before)
            raise
        validation = validate_design(s.design)
        _bump_revision(s)
        return s.design, validation


def encode_design_snapshot(design: Design) -> tuple[str, int]:
    """Serialize ``design`` to a gzip+base64 payload for a SnapshotLogEntry.

    The design's own ``feature_log`` and ``feature_log_cursor`` are stripped
    before encoding to prevent recursive nesting (a snapshot must never embed
    other snapshots). Repair proposals belong to the live branch and are
    excluded before serialization, so recovery cannot resurrect old proposals.

    Returns ``(payload_b64, uncompressed_byte_length)``.
    """
    stripped = design.model_copy(
        update={
            "feature_log": [],
            "feature_log_cursor": -1,
            "feature_log_sub_cursor": None,
            "loadouts": [],
            "active_loadout_id": None,
        }
    )
    raw = stripped.model_dump_json(exclude={"repair_draft"}).encode("utf-8")
    # Interactive edits write both pre- and post-state snapshots. Level 3 keeps
    # nearly all of gzip's size reduction while taking roughly one third of the
    # CPU time of level 6 on Voltron-scale designs. Optional recovery retention
    # is bounded separately by encoded bytes; execution/memory limits are separate.
    # Recovery bytes are part of pinned assembly source revisions. Identical
    # recorded inputs must not acquire different source digests from gzip time.
    gz = gzip.compress(raw, compresslevel=3, mtime=0)
    return base64.b64encode(gz).decode("ascii"), len(raw)


def decode_design_snapshot(payload_b64: str) -> Design:
    """Inverse of :func:`encode_design_snapshot`.  Raises ``ValueError`` on bad input."""
    if not payload_b64:
        raise ValueError("empty snapshot payload")
    raw = gzip.decompress(base64.b64decode(payload_b64.encode("ascii")))
    return Design.model_validate_json(raw)


def _evict_oldest_payloads_if_over_budget(design: Design) -> None:
    """Compatibility hook; new recording uses copy-on-write checkpoint retention.

    Do not mutate a shared design or its undo/loadout histories here.
    """
    return None


def mutate_with_feature_log(
    op_kind: SnapshotOpKind,
    label: str,
    params: dict,
    fn: Callable[[Design], Design | MutationReport | None],
    *,
    expected_revision: int | None = None,
    initial_design: Design | None = None,
) -> tuple[Design, ValidationReport, SnapshotLogEntry]:
    """Capture a pre-state snapshot, apply ``fn``, append a SnapshotLogEntry,
    reconcile cluster membership, validate, and push undo.

    ``fn`` is called with the active design.  It may either:
    - Return a new ``Design`` (immutable style — preferred for routes that
      build the post-mutation design via pure functions in ``backend.core``),
      OR
    - Mutate the design in-place and return ``None`` or a ``MutationReport``.

    The pre-state snapshot stored in the log entry is the design state BEFORE
    ``fn`` runs.  This is the revert target for
    ``POST /design/features/{index}/revert``.

    Replayable recipes retain bounded optional recovery checkpoints; missing
    bodies are reconstructed from the complete input history. Legacy recovery
    bodies remain intact when no native reconstruction path is available.

    Returns ``(design, validation_report, snapshot_entry)``.  Raises HTTP 404
    if no active design and no explicit ``initial_design`` was supplied. The
    optional initial document is used only for an empty session, under the same
    lock and transaction as its first feature. Failure restores the empty
    session; success keeps the initial empty model as the undo target. An active
    document is never replaced by this option.

    Use this for the eight major auto-op routes (auto-scaffold variants,
    auto-break, auto-merge, auto-crossover, create-near/far-ends) and bulk
    overhang manager operations.
    """
    from backend.api.feature_recording import record_feature

    with _lock:
        _require_compatibility_write("mutate_with_feature_log")
        current = _sessions.get(get_current_doc())
        if current is None or current.design is None:
            # An initial model is unused when a legacy document is already
            # active; only an actual initialization crosses this boundary.
            _require_live_design(initial_design)
        s = _session()
        if s.design is None and initial_design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        if expected_revision is not None and s.revision != expected_revision:
            raise HTTPException(409, detail={
                "message": "Design changed while this operation was being prepared.",
                "expected_revision": expected_revision, "current_revision": s.revision,
            })
        initialized = s.design is None
        if initialized:
            s.design = initial_design
        try:
            _assert_active_loadout_editable(s.design)
            return record_feature(s, op_kind, label, params, fn)
        except BaseException:
            if initialized:
                # record_feature restores its undo/revision/request state;
                # the outer creation boundary additionally restores no model.
                s.design = None
            raise


def mutate_with_minor_log(
    op_subtype: MinorOpSubtype,
    label: str,
    params: dict,
    fn: Callable[[Design], Design | MutationReport | None],
) -> tuple[Design, ValidationReport, MinorMutationLogEntry]:
    """Wrap a minor user-driven mutation: append it to the open RoutingClusterLogEntry,
    or open a new cluster if the last log entry isn't a non-evicted cluster.

    A "Fine Routing" cluster groups consecutive minor ops; any
    snapshot-emitting endpoint (``mutate_with_feature_log``) implicitly closes
    the current cluster because it appends a SnapshotLogEntry, after which
    the next ``mutate_with_minor_log`` call finds the last entry isn't a
    cluster and starts a fresh one.

    For NEW cluster: pre-state is encoded BEFORE ``fn`` runs and stored as
    ``cluster.pre_state_gz_b64`` (the revert target). For both NEW and APPEND:
    after ``fn`` runs and clusters are reconciled, ``cluster.post_state_gz_b64``
    is re-encoded so the cluster always has a current post-state for forward
    seek / latest-state queries.

    Each call pushes one undo entry — every minor op is individually
    Ctrl-Z-undoable just like before.

    ``fn`` may either return a new ``Design`` (immutable style) OR mutate the
    active design in-place and return ``None`` or a ``MutationReport``.

    Returns ``(design, validation_report, minor_entry)``.
    """
    from backend.api.feature_recording import record_minor

    with _lock:
        _require_compatibility_write("mutate_with_minor_log")
        s = _session()
        if s.design is None:
            raise HTTPException(status_code=404, detail="No active design.")
        from backend.core.simulation_presentation import presentation_command
        if not presentation_command(op_subtype, params):
            _assert_active_loadout_editable(s.design)
        return record_minor(s, op_subtype, label, params, fn)


def _restore_edit_snapshot(snapshot: Design, current: Design) -> Design:
    """File location/signoff and viewport annotations are not editable topology content.

    Annotations are display-only view metadata saved through their own route (no undo
    entry), so undo/redo must neither rewind them to an older list nor resurrect a
    deleted one unless an explicit presentation checkpoint is crossed. Repair proposals also
    remain current within the same branch; cross-branch undo restores that
    branch's own proposal. Source retention may refuse before stacks change.
    """
    if snapshot.id != current.id:
        return snapshot
    if snapshot.active_loadout_id == current.active_loadout_id:
        from backend.api.part_repair_document import restore_recovery_metadata
        snapshot = restore_recovery_metadata(current, snapshot)
    from backend.core.presentation_checkpoints import restore_history_channels
    return snapshot.model_copy(update={
        **restore_history_channels(current, snapshot),
        "metadata": snapshot.metadata.model_copy(update={
            "identity_last_known_path": current.metadata.identity_last_known_path,
            "identity_confirmed_at": current.metadata.identity_confirmed_at,
        }),
    })


def undo() -> tuple[Design, ValidationReport]:
    """Restore the previous design state.

    Returns (design, report).  Raises HTTP 404 if nothing to undo.
    """
    with _lock:
        _require_compatibility_write("undo")
        s = _session()
        if not s.history:
            raise HTTPException(status_code=404, detail="Nothing to undo.")
        _require_live_design(s.history[-1], lifecycle="undo")
        restored = _restore_edit_snapshot(s.history[-1], s.design)
        _assert_occupancy(restored)
        s.redo.append(_snapshot_copy(s.design))
        s.history.pop()
        s.design = restored
        report = validate_design(s.design)
        _bump_revision(s)
        return s.design, report


def redo() -> tuple[Design, ValidationReport]:
    """Re-apply the last undone mutation.

    Returns (design, report).  Raises HTTP 404 if nothing to redo.
    """
    with _lock:
        _require_compatibility_write("redo")
        s = _session()
        if not s.redo:
            raise HTTPException(status_code=404, detail="Nothing to redo.")
        _require_live_design(s.redo[-1], lifecycle="redo")
        restored = _restore_edit_snapshot(s.redo[-1], s.design)
        _assert_occupancy(restored)
        s.history.append(_snapshot_copy(s.design))
        s.redo.pop()
        s.design = restored
        report = validate_design(s.design)
        _bump_revision(s)
        return s.design, report


def clear_history() -> None:
    """Discard both undo and redo history for the current doc (e.g. after loading
    a new design from disk)."""
    with _lock:
        _require_compatibility_write("clear_history")
        s = _session()
        s.history.clear()
        s.redo.clear()
        s.workspace_heads.clear()
        s.pdb_atomistic = None


def close_session() -> None:
    """Erase the current document's design and history.

    Also clears the shared protein library (preserves the historical
    single-document "Close Session" semantics).  The multi-document close path
    (:func:`drop_doc`, used by ``DELETE /documents/{id}``) leaves the library
    intact so other open documents keep their assets.
    """
    with _lock:
        _require_compatibility_write("close_session")
        from backend.api.shared_part_sessions import detach
        s = detach(sys.modules[__name__], get_current_doc())
        s.design = None
        s.history.clear()
        s.redo.clear()
        s.workspace_heads.clear()
        s.pdb_atomistic = None
        _bump_revision(s)
        _protein_library.clear()
        from backend.core.conjugation import clear_conjugation_candidate_cache
        from backend.core.protein_metrics import clear_protein_process_metrics

        clear_conjugation_candidate_cache()
        clear_protein_process_metrics()


def snapshot() -> None:
    """Push the current design onto the undo stack without changing it.

    Use this before starting a multi-step operation (e.g., step-by-step autostaple)
    so the entire operation is undoable as a single Ctrl-Z.
    """
    with _lock:
        _require_compatibility_write("snapshot")
        s = _session()
        _assert_active_loadout_editable(s.design)
        if s.design is not None:
            s.history.append(_snapshot_copy(s.design))
        s.redo.clear()


def get_pdb_atomistic() -> object | None:
    """Return the stored PDB atomistic model for the current doc, or None."""
    with _lock:
        return _session().pdb_atomistic


def set_pdb_atomistic(model: object | None) -> None:
    """Store a pre-built atomistic model from PDB import for the current doc."""
    with _lock:
        _require_compatibility_write("set_pdb_atomistic")
        _session().pdb_atomistic = model


def add_protein_asset(asset: ProteinAsset) -> None:
    """Add (or replace) a protein asset in the shared session library."""
    with _lock:
        _require_compatibility_write("add_protein_asset")
        _protein_library[asset.id] = asset


def get_protein_asset(asset_id: str) -> ProteinAsset | None:
    """Return a library protein asset by id, or None."""
    with _lock:
        return _protein_library.get(asset_id)


def list_protein_assets() -> list[ProteinAsset]:
    """Return all protein assets in the shared session library."""
    with _lock:
        return list(_protein_library.values())


def remove_protein_asset(asset_id: str) -> bool:
    """Remove a protein asset from the library.  Returns True if it existed."""
    with _lock:
        _require_compatibility_write("remove_protein_asset")
        return _protein_library.pop(asset_id, None) is not None


def set_design_silent(d: Design) -> None:
    """Update the active design without pushing to the undo stack.

    Use for intermediate steps in a multi-step operation where snapshot()
    was already called before the first step.
    """
    with _lock:
        _require_compatibility_write("set_design_silent")
        _require_live_design(d)
        s = _session()
        from backend.api.shared_part_sessions import replacement_owner
        s = replacement_owner(sys.modules[__name__], get_current_doc(), s, d)
        _assert_active_loadout_editable(s.design, d)
        _assert_photoproduct_dependencies(d)
        _assert_occupancy(d, s.design)
        s.design = d
        _bump_revision(s)
