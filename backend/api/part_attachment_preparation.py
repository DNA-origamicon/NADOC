"""Private, actually replayed source prefix retained only by a picker worker.

No saved output or recovery snapshot is evidence. The append still scans the
recipe contracts and compares the complete replayed authoring state.
"""
from contextvars import ContextVar

_prepared = ContextVar('attachment_prepared_prefix', default=None)


def _key(source):
    from backend.core.part_history_proof import command_rows, digest
    from backend.core.part_np_fitting_contract import contract_defaults
    return digest({'root': source.recipe_root.model_dump(mode='json') if source.recipe_root else None,
                   'inputs': source.input_sources,
                   'commands': list(command_rows(source, None)),
                   'engine': contract_defaults()})


def prepare(source):
    from backend.api.part_proof_commands import execute_long, dependencies
    from backend.api.part_recipe_prefix import ReplayPrefix
    from backend.core.part_history_contract import assess_part_history
    from backend.core.part_history_proof import root_design, command_rows
    _prepared.set(None)
    key = _key(source)
    prefix = ReplayPrefix(source, len(source.feature_log))
    last = None

    def execute(kind, current, params):
        nonlocal last
        last = prefix.execute(execute_long, kind, current, params)
        return last

    proof = assess_part_history(source, execute=execute, dependencies=dependencies)
    if proof['status'] in {'verified', 'reproduced_import'} and key == _key(source):
        tip = last if last is not None else root_design(source.recipe_root, input_sources=source.input_sources)
        _prepared.set((key, tip, len(list(command_rows(source, None))), prefix.log))


def resume(source, executor):
    from backend.api.part_proof_commands import execute_long
    prepared = _prepared.get()
    # A custom executor must never receive another executor's certificate.
    if prepared is None or executor is not execute_long or prepared[0] != _key(source):
        return None
    _, tip, count, log = prepared
    return tip.model_copy(deep=True), count, list(log)
