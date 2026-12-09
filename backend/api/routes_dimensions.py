"""Shared document measurements; neither geometry nor topology is modified."""
from typing import Literal
from fastapi import APIRouter, HTTPException
from backend.api import state, assembly_state
from backend.core.dimensions import DimensionChanges, merge_dimensions

router = APIRouter()


def source(kind):
    return assembly_state if kind == 'assembly' else state


def _check(document, changes):
    if document.id != changes.document_id:
        raise HTTPException(409, 'Measurement document is no longer active.')
    if document.feature_log_cursor != -1 or getattr(document, 'feature_log_sub_cursor', None) is not None:
        raise HTTPException(409, 'Return to the latest feature before editing dimensions.')
    try:
        return merge_dimensions(document.dimensions, changes)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def _response(document, revision):
    return {'document_id': document.id, 'dimensions': [d.model_dump(mode='json') for d in document.dimensions],
            'revision': revision, 'feature_log': [row.model_dump(mode='json') for row in document.feature_log],
            'feature_log_cursor': document.feature_log_cursor}


def record_assembly_dimensions(body: DimensionChanges):
    from datetime import datetime, timezone
    from backend.core.models import SnapshotLogEntry
    from backend.api.assembly_command_replay import command_params
    with assembly_state._lock:
        session = assembly_state._session()
        document = session.assembly
        if document is None:
            raise HTTPException(404, 'No active assembly')
        dimensions = _check(document, body)
        if dimensions == document.dimensions:
            return _response(document, session.revision)
        candidate = document.model_copy(update={'dimensions': dimensions})
        pre, pre_size = assembly_state.encode_assembly_snapshot(document)
        post, post_size = assembly_state.encode_assembly_snapshot(candidate)
        entry = SnapshotLogEntry(op_kind='dimensions-change', label='Update dimensions', params=command_params(body),
            timestamp=datetime.now(timezone.utc).isoformat(),
            design_snapshot_gz_b64=pre, snapshot_size_bytes=pre_size,
            post_state_gz_b64=post, post_state_size_bytes=post_size)
        updated = candidate.model_copy(update={'feature_log': [*document.feature_log, entry]})
        session.history.append(document.model_copy(deep=True))
        assembly_state._trim_to(session.history, assembly_state._undo_cap_for(document))
        session.redo.clear()
        session.assembly = updated
        session.revision += 1
        return _response(updated, session.revision)


def apply_changes(kind, changes):
    if kind == 'assembly':
        return record_assembly_dimensions(changes)
    from backend.api.feature_recording import record_feature
    from backend.api.part_dimension_commands import build
    with state._lock:
        session = state._session()
        document = session.design
        if document is None:
            raise HTTPException(404, 'No active part')
        dimensions = _check(document, changes)
        state._assert_active_loadout_editable(document)
        if dimensions == document.dimensions:
            return _response(document, session.revision)
        params = {**changes.model_dump(mode='json'), '_proof_version': 1}
        updated, _, _ = record_feature(session, 'dimensions-change', 'Update dimensions', params,
                                      lambda source: build(source, params))
        return _response(updated, session.revision)


@router.get('/{kind}/dimensions')
def get_dimensions(kind: Literal['design', 'assembly'], document_id: str):
    module = source(kind)
    document = module.get_or_404()
    if document.id != document_id:
        raise HTTPException(409, 'Measurement document is no longer active.')
    return {'document_id': document.id, 'dimensions': [d.model_dump(mode='json') for d in document.dimensions], 'revision': module.revision()}


@router.patch('/{kind}/dimensions')
def change_dimensions(kind: Literal['design', 'assembly'], body: DimensionChanges):
    return apply_changes(kind, body)
