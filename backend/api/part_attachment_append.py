"""Native attachment of a captured live revision, without replaying its past.

The job host supplies the capture context. This records exactly the new editor
command and preserves preceding definitions; it never certifies old history.
Independent verification and history edits retain their separate replay path.
"""
from backend.core.part_command_errors import CommandContractError
from backend.core.models import SnapshotLogEntry


def append_live_attachment(source, request, header, executor, *, metadata=None):
    if (type(header.get('attachment_recording_version')) is not int
            or header['attachment_recording_version'] != 1
            or request.operation != 'append' or request.kind != 'nanoparticle-attach-overhang'
            or type(header.get('source_revision')) is not int
            or header['source_revision'] < 0
            or header['source_revision'] != request.expected_revision
            or header.get('source_design_id') != source.id
            or source.recipe_root is None
            or source.feature_log_cursor != -1 or source.feature_log_sub_cursor is not None):
        raise CommandContractError('Attachment requires its exact captured live revision',
                                   code='invalid_capture_context')
    from backend.api import state
    from backend.api.part_evaluation_append import _legacy_definition
    from backend.api.nanoparticle_attachment import attachment_candidates
    from backend.api.part_np_fitting_commands import _source
    from backend.api.part_np_fitting_source_scope import source_validation_scope

    # The capture owns this graph. Keep the source log separate from the append,
    # and retain truthful new recovery without rebuilding historical checkpoints.
    current = source.copy_with(feature_log=list(source.feature_log))
    pre, pre_size = state.encode_design_snapshot(current)
    with source_validation_scope(current, request.params['nanoparticle_id']):
        if request.params.get('strand_id') is None:
            _source(current, request.params['nanoparticle_id'])
            handles = dict.fromkeys(strand_id for strand_id, _variant in attachment_candidates(
                current, request.params['nanoparticle_id'], request.params['overhang_id']))
        else:
            handles = [request.params['strand_id']]
        failures = []
        for strand_id in handles:
            selected = request.model_copy(update={'params': {**request.params, 'strand_id': strand_id}})
            identity, kind, label, params = _legacy_definition(current, selected, header)
            try:
                updated = executor(kind, current, params)
            except ValueError as error:
                failures.append(str(error))
                continue
            break
        else:
            raise ValueError('; '.join(failures) or 'No compatible nanoparticle handle could be fitted.')
    post, post_size = state.encode_design_snapshot(updated)
    entry = SnapshotLogEntry(id=identity, timestamp=header['timestamp'], op_kind=kind,
        label=label, params=params, design_snapshot_gz_b64=pre, snapshot_size_bytes=pre_size,
        post_state_gz_b64=post, post_state_size_bytes=post_size)
    candidate = updated.copy_with(id=source.id, feature_log=[*source.feature_log, entry],
                                  feature_log_cursor=-1, feature_log_sub_cursor=None)
    if metadata is not None:
        metadata['attachment_evaluation'] = {
            'version': 1, 'basis': 'captured_live_revision',
            'source_revision': header['source_revision'], 'source_design_id': source.id,
            'feature_id': identity, 'prefix_entry_count': len(source.feature_log),
            'history_replayed': False,
        }
        metadata['source_assessment'] = {
            'status': 'not_run', 'verification_scope': 'whole_history',
            'reason': 'native_attachment_command_on_captured_revision',
        }
    return candidate
