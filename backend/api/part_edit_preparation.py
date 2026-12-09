"""Prepare native edit checkpoints on document opening, not on first Delete.

Only real command execution populates ReplayChain. Recovery bodies are never
inputs and the ordinary edit proof still compares the complete authoring state.
"""
from collections import OrderedDict
from threading import Lock
from weakref import ref

_lock = Lock()
_prepared = OrderedDict()


def prime(design, *, checkpoint=lambda: None, resume=False):
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.part_history_proof import command_rows
    from backend.core.part_replay_cache import ReplayChain
    chain = ReplayChain.for_design(design)
    boundaries, position = set(), 0
    for entry in design.feature_log:
        position += len(list(command_rows(design.model_copy(update={'feature_log': [entry]}), None)))
        boundaries.add(position)
    position = 0

    def run(kind, source, params):
        nonlocal position
        result = chain.run(execute, kind, source, params)
        position += 1
        if position in boundaries:
            chain.remember(execute, result)
        return result

    if resume:
        def restore():
            nonlocal position
            previous = chain.resume_before(execute, design, len(design.feature_log))
            if previous is None:
                return None
            _, position, current = previous
            return current, position
        run.resume_prefix = restore

    return assess_part_history(design, execute=run, dependencies=dependencies, checkpoint=checkpoint)


def prepare_current():
    from backend.api import state
    from backend.api.doc_context import get_current_doc
    from backend.api.part_history_verification import _slot
    source, revision = state.get_design_with_revision()
    if source is None or not source.recipe_root or not source.feature_log or source.feature_log_cursor != -1:
        return
    doc = get_current_doc()
    with _lock:
        previous = _prepared.get(doc)
        if previous and previous[0]() is source and previous[1] == revision:
            return
    if not _slot.acquire(blocking=False):
        return  # Opening a tab must not interrupt an existing edit/audit.
    try:
        from backend.api.part_recipe_edit import supports_recipe_edit
        if not supports_recipe_edit(source, source.feature_log[-1]):
            return
        source, captured, revision = state.capture_design_for_verification()

        def checkpoint():
            if not state.verification_source_matches(doc, source, revision):
                raise ValueError('History preparation superseded')

        result = prime(captured, checkpoint=checkpoint, resume=previous is not None)
        checkpoint()
        with _lock:
            _prepared[doc] = ref(source), revision, result['status']
            _prepared.move_to_end(doc)
            while len(_prepared) > 16:
                _prepared.popitem(last=False)
    except ValueError:
        # A stale or unsupported file can still be viewed. The edit path keeps
        # its independent proof and diagnostic refusal.
        return
    finally:
        _slot.release()
