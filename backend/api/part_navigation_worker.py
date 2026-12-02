"""Bounded, read-only numerical replay for history navigation.

Only recorded inputs in the requested prefix cross the process boundary. The
caller retains document/presentation state and owns the revision-checked commit.
"""
from time import monotonic

from fastapi import HTTPException

from backend.api.part_verification_worker import VerificationWorker, WorkerLimit
from backend.core.models import Design
from backend.core.part_history_proof import command_rows


def needs_worker(source, log):
    return any('engine' in params or 'placement_engine' in params
               for _, _, params in command_rows(source.copy_with(feature_log=log), 2000))


def _evaluate(source, operation):
    from backend.api.part_evaluation_worker import native_thread_limit
    from backend.api.part_history_navigation import replay_prefix
    from backend.api.part_proof_commands import execute_long

    try:
        with native_thread_limit():
            candidate = replay_prefix(source, source.feature_log, executor=execute_long)
        return {'status': 'ready', 'issues': [], 'candidate': candidate.model_dump(mode='json')}
    except HTTPException as error:
        issue = error.detail if isinstance(error.detail, dict) else {'detail': error.detail}
        return {'status': 'failed', 'issues': [issue]}


def _run(input_name, input_size, output_name):
    from backend.api.part_evaluation_worker import run_operation, MAX_CANDIDATE_BYTES
    run_operation(input_name, input_size, output_name, _evaluate, MAX_CANDIDATE_BYTES)


class NavigationWorker(VerificationWorker):
    def __init__(self, source):
        from backend.api.part_evaluation_worker import MAX_CANDIDATE_BYTES
        super().__init__({'source': source, 'operation': {}}, _target=_run,
                         _result_limit=MAX_CANDIDATE_BYTES, _name='nadoc-history-navigation')

    def result(self):
        return self._read_result()


def replay_bounded(source, log):
    from backend.api.part_history_verification import _slot
    from backend.core.part_recovery_storage import RECOVERY_PAYLOAD_FIELDS

    # No live geometry, loadout bodies or recovery snapshots are replay inputs.
    def without_recovery(row):
        changes = {field: '' for field in RECOVERY_PAYLOAD_FIELDS if field in type(row).model_fields}
        if hasattr(row, 'children'):
            changes['children'] = [without_recovery(child) for child in row.children]
        return row.model_copy(update=changes)

    recipe = Design(id=source.id, recipe_root=source.recipe_root,
                    input_sources=source.input_sources,
                    feature_log=[without_recovery(row) for row in log])
    if not _slot.acquire(blocking=False):
        raise HTTPException(429, detail='Part evaluation is busy; retry history navigation.')
    worker = None
    try:
        worker = NavigationWorker(recipe)
        worker.start()
        deadline = monotonic() + min(1800, 180 + 60 * len(log))
        while not worker.wait(0.1):
            if monotonic() >= deadline:
                raise HTTPException(408, detail='History navigation replay timed out')
        result = worker.result()
        if result.get('status') != 'ready':
            raise HTTPException(409, detail=(result.get('issues') or
                [{'code': 'history_recipe_invalid'}])[0])
        return Design.model_validate(result['candidate'])
    except WorkerLimit as error:
        raise HTTPException(413, detail=str(error)) from error
    finally:
        try:
            if worker is not None:
                worker.close()
        finally:
            _slot.release()
