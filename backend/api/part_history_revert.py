"""Bounded replay for destructive history truncation, without trusting snapshots."""
from fastapi import HTTPException
from backend.core.part_history_proof import command_rows


def retained_log(source, index, sub_index=None):
    if not 0 <= index < len(source.feature_log):
        raise ValueError('Feature index is out of range')
    log = list(source.feature_log[:index])
    row = source.feature_log[index]
    if sub_index is not None:
        if row.feature_type != 'routing-cluster' or not 0 <= sub_index < len(row.children):
            raise ValueError('Invalid Fine Routing sub_index')
        if sub_index:
            log.append(row.model_copy(update={'children': row.children[:sub_index]}))
    return log


def needs_job(source, index, sub_index=None):
    log = retained_log(source, index, sub_index)
    return any('engine' in params or 'placement_engine' in params
               for _, _, params in command_rows(source.copy_with(feature_log=log), 2000))


def start_if_needed(source, revision, index, sub_index=None):
    try:
        required = needs_job(source, index, sub_index)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not required:
        return None
    from backend.api.part_evaluation_jobs import start
    return start({'operation': 'revert', 'index': index, 'sub_index': sub_index,
                  'expected_revision': revision}, expected_source=source)


def prepare_revert(source, index, sub_index, executor):
    from backend.api.part_recipe_edit import regenerate
    from backend.core.part_structure_gate import require_valid_structure
    from backend.core.validator import validate_design
    candidate = regenerate(source, retained_log(source, index, sub_index), lambda: None,
                           executor=executor, attribute_failures=True, preserve_document=False)
    require_valid_structure(candidate)
    return candidate, validate_design(candidate)
