"""Failure-atomic standard-part history recording.

State owns the document lock. These functions run inside that lock and retain
the existing single design copy and snapshot/diff formats. This is a recording
transaction, not an isolated evaluator: legacy callbacks may mutate in place.
"""
from contextlib import contextmanager
from datetime import datetime, timezone

from fastapi import HTTPException

from backend.api import doc_context
from backend.core.cluster_reconcile import MutationReport
from backend.core.models import Design, MinorMutationLogEntry, RoutingClusterLogEntry, SnapshotLogEntry


@contextmanager
def _transaction(session, state):
    state._require_compatibility_write("feature_recording")
    before = state._snapshot_copy(session.design)
    history = list(session.history)
    redo = list(session.redo)
    revision = session.revision
    request_revision = doc_context.current_request_revision()
    request_entry = doc_context.current_request_feature_log_entry_id()
    try:
        yield before
    except BaseException:
        from backend.api.part_validation_state import invalidate
        invalidate(session)
        # Restore even cancellation, and even after the history append evicted
        # the oldest bounded-deque item or request publication partially ran.
        session.design = before
        session.history.clear()
        session.history.extend(history)
        session.redo.clear()
        session.redo.extend(redo)
        session.revision = revision
        doc_context.set_request_revision(request_revision)
        doc_context.set_request_feature_log_entry_id(request_entry)
        raise


def _run(session, before, fn, state, *, retry=True, command=None, loop_command=None):
    state._require_compatibility_write("feature_recording_callback")
    from backend.api.part_connection_version_commands import metadata_policy
    from backend.api.part_annotation_commands import NUCLEOTIDE_KINDS
    from backend.core.simulation_presentation import presentation_command, strip_presentation
    cosmetic = command is not None and presentation_command(*command)
    preserve_topology = cosmetic or command is not None and (
        metadata_policy(*command) or command[0] == "extension-delete"
        or command[0] in NUCLEOTIDE_KINDS
        or command[0] in {"dimensions-change", "staple-groups-set", "annotations-state", "view-volumes-state", "flexible-relax", "corner", "phase-miter", "bevel"})
    result = fn(session.design)
    report = None
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[0], Design):
        session.design = result[0]
        report = result[1] if isinstance(result[1], MutationReport) else None
    elif isinstance(result, Design):
        session.design = result
    elif isinstance(result, MutationReport):
        report = result
    if cosmetic:
        # Check the entire model, not the deliberately partial legacy fingerprint.
        # This keeps the protected-loadout exception limited to presentation.
        if strip_presentation(before.model_dump(mode="json")) != strip_presentation(session.design.model_dump(mode="json")):
            raise HTTPException(409, detail="Presentation command changed simulation content")
    # Residue poses do not change topology or placement membership. Reconciliation
    # can widen a partial owner and move unselected material as a side effect.
    # Corner explicitly rebuilds wedge membership and connections; inheritance
    # from pre-corner clusters would undo that rebase and apply poses twice.
    if not preserve_topology:
        reconciled = state.reconcile_cluster_membership(before, session.design, report)
        session.design = state._retry_pending_ligations(before, reconciled) if retry else reconciled
    from backend.core.strand_loops import require_loop_transition
    try:
        require_loop_transition(before, session.design, command[0] if command else loop_command)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error
    from backend.core.part_repair_document import preserve_repair_draft
    session.design = preserve_repair_draft(before, session.design)
    # Preserve the established photoproduct gate and diagnostic exactly.
    from backend.core.photoproducts import stale_photoproduct_ids
    stale = stale_photoproduct_ids(session.design)
    if stale:
        raise HTTPException(409, detail={
            "code": "photoproduct_dependency",
            "message": "This edit would delete or change a formed TT-CPD endpoint. Remove the photoproduct first, then retry.",
            "photoproduct_ids": stale,
        })
    state._assert_occupancy(session.design, before)


def _publish(session, before, parent_id, state):
    state._require_compatibility_write("feature_recording_publication")
    # A validation report may contain warnings/errors on an editable draft;
    # preserve that contract. An exception, however, must never publish state.
    from backend.api.assembly_edit_context import stamp_features
    stamp_features(before, session.design)
    from backend.core.part_recovery_checkpoints import compact_design
    session.design = compact_design(session.design)
    validation = state.validate_design(session.design)
    session.history.append(before)
    session.redo.clear()
    state._bump_revision(session)
    state.set_request_feature_log_entry_id(parent_id)
    return validation


def record_feature(session, op_kind, label, params, fn, *, entry_id=None, timestamp=None):
    # Local import keeps state the lock-owning composition root and preserves
    # its existing injected encode/reconcile/validation hooks.
    from backend.api import state
    from backend.api.part_extrusion_edit_inputs import KINDS as EXTRUSION_KINDS

    if op_kind in EXTRUSION_KINDS and (
        session.design.feature_log_cursor != -1
        or session.design.feature_log_sub_cursor is not None
    ):
        raise HTTPException(409, detail={
            "code": "historical_cursor",
            "detail": "Return to the latest feature before creating an extrusion",
        })

    with _transaction(session, state) as before:
        prefix = before
        if op_kind == "bundle-create" and (before.helices or before.feature_log):
            # A fresh bundle starts an empty recipe. Its F0 cache is that prefix;
            # the transaction's undo source remains the exact previous part.
            from backend.core.part_history_contract import create_empty_part
            prefix = create_empty_part(params.get("name", "Bundle"), params.get("lattice_type", "HONEYCOMB"))
            prefix.id = before.id
        pre, pre_size = state.encode_design_snapshot(prefix)
        _run(session, before, fn, state,
             retry=op_kind not in {"auto-break", "full-autostaple", "cluster-join", "relax-origami"},
             command=(op_kind, params))
        from backend.api.part_proof_commands import PROOF_SNAPSHOT_KINDS
        if op_kind in PROOF_SNAPSHOT_KINDS:
            from backend.api.part_proof_commands import PROOF_VERSION
            version = PROOF_VERSION
            if op_kind == 'phase-miter':
                from backend.api.part_phase_miter_commands import Command
                version = Command.model_validate(params).proof_version
            if op_kind == 'bevel':
                from backend.api.part_bevel_commands import BevelCommand
                version = BevelCommand.model_validate(params).proof_version
            if op_kind == 'corner':
                from backend.api.part_corner_commands import CornerCommand
                version = CornerCommand.model_validate(params).proof_version
            params = {**params, "_proof_version": version}
            if (op_kind == "bundle-create" and not before.feature_log and not before.helices
                    and before.recipe_root is not None):
                session.design.recipe_root = before.recipe_root
        post, post_size = state.encode_design_snapshot(session.design)
        entry = SnapshotLogEntry(
            **({"id": entry_id} if entry_id is not None else {}),
            op_kind=op_kind, label=label, params=params,
            timestamp=timestamp or datetime.now(timezone.utc).isoformat(),
            design_snapshot_gz_b64=pre, snapshot_size_bytes=pre_size,
            post_state_gz_b64=post, post_state_size_bytes=post_size,
        )
        session.design.feature_log.append(entry)
        validation = _publish(session, before, entry.id, state)
        return session.design, validation, entry


def record_minor(session, op_subtype, label, params, fn):
    from backend.api import state
    from backend.core.design_diff import encode_child_diff
    from backend.api.part_proof_commands import PROOF_MINOR_KINDS, PROOF_VERSION

    if op_subtype in PROOF_MINOR_KINDS:
        from backend.api.part_structural_commands import HELIX_UPDATE_VERSION
        version = HELIX_UPDATE_VERSION if op_subtype == 'helix-update' else PROOF_VERSION
        params = {**params, "_proof_version": version}

    with _transaction(session, state) as before:
        # Fine Routing commands record the positions they act on (version 2), so
        # replay after an upstream routing rerun finds whatever strand/crossover
        # occupies them, not a stale id. A position that cannot be named keeps v1.
        from backend.core.positional_refs import PositionNotOccupied, to_positional
        try:
            params = to_positional(op_subtype, params, before)
        except (PositionNotOccupied, KeyError, IndexError, TypeError):
            pass
        last = session.design.feature_log[-1] if session.design.feature_log else None
        append = isinstance(last, RoutingClusterLogEntry) and not last.evicted and bool(last.pre_state_gz_b64)
        if not append:
            pre, pre_size = state.encode_design_snapshot(before)
        from backend.core.simulation_presentation import presentation_command
        cosmetic_command = (op_subtype, params) if presentation_command(op_subtype, params) else None
        _run(session, before, fn, state, command=cosmetic_command, loop_command=op_subtype)
        post, post_size = state.encode_design_snapshot(session.design)
        added, removed, modified, size = encode_child_diff(before, session.design)
        timestamp = datetime.now(timezone.utc).isoformat()
        entry = MinorMutationLogEntry(
            op_subtype=op_subtype, label=label, params=params, timestamp=timestamp,
            diff_added_b64=added, diff_removed_b64=removed,
            diff_modified_b64=modified, diff_size_bytes=size,
        )
        if append:
            cluster = session.design.feature_log[-1]
            cluster.children.append(entry)
            cluster.post_state_gz_b64 = post
            cluster.post_state_size_bytes = post_size
        else:
            cluster = RoutingClusterLogEntry(
                label="Fine Routing", timestamp=timestamp, children=[entry],
                pre_state_gz_b64=pre, pre_state_size_bytes=pre_size,
                post_state_gz_b64=post, post_state_size_bytes=post_size,
            )
            session.design.feature_log.append(cluster)
        validation = _publish(session, before, cluster.id, state)
        return session.design, validation, entry
