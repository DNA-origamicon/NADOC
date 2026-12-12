"""Picker-time source isolation and exact-revision reuse for one NP edit."""
from backend.core.part_command_errors import CommandContractError


def capture_source(source, *, preserve_entry_types=True, model_copies=None):
    """Apply the native attachment's source admission before isolated copying."""
    from backend.api.part_np_application_commands import _work_admission
    from backend.core.part_verification_capture import capture

    _work_admission(source)
    return capture(source, preserve_entry_types=preserve_entry_types,
                   **({'model_copies': model_copies} if model_copies is not None else {}))


def prepared_for_request(session, request, *, doc_id, policy_generation):
    """Caller holds state lock; cached input is never authority for a new owner."""
    if request.operation != 'append' or request.kind != 'nanoparticle-attach-overhang':
        return None
    from backend.api import part_evaluation_capture as rollout
    from backend.api.nanoparticle_attachment_warmup import prepared_capture

    rollout._revision(session.design, request, session.revision)
    if not rollout.NP_FITTING_APPEND_ENABLED:
        raise CommandContractError('Nanoparticle fitting append is disabled on this server',
                                   code='np_fitting_append_unavailable')
    key = (doc_id, session.identity, session.revision, request.params.get('nanoparticle_id'))
    return prepared_capture(key, source=session.design, policy_generation=policy_generation)
