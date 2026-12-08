"""Navigate using disposable checkpoints; never used for construction proof.

Full independent replay stays in part_history_proof/part_recipe_edit. A failed
or unavailable checkpoint falls back to native input replay. Numerical suffixes
continue to use the supervised navigation worker.
"""
from fastapi import HTTPException
from gzip import BadGzipFile
from types import SimpleNamespace
from zlib import error as ZlibError


def recover_prefix(source, log):
    from backend.api import state
    from backend.api.part_history_navigation import replay_prefix
    from backend.api.part_navigation_worker import needs_worker
    from backend.api.part_recipe_edit import regenerate
    from backend.api.part_recovery_budget import RecoveryBudget
    from backend.core.part_structure_gate import require_valid_structure

    if source.recipe_root is None:
        return replay_prefix(source, log)
    for index in range(len(log) - 1, -1, -1):
        entry = log[index]
        payload = getattr(entry, 'post_state_gz_b64', '')
        if not payload or getattr(entry, 'evicted', False):
            continue
        # A partial routing group retains its parent's full POST payload. It
        # cannot stand for a child prefix; start before that group instead.
        original = source.feature_log[index]
        if entry.feature_type == 'routing-cluster' and len(entry.children) != len(original.children):
            continue
        suffix = log[index + 1:]
        if needs_worker(source, suffix):
            continue
        try:
            checkpoint = state.decode_design_snapshot(payload)
            if (checkpoint.id != source.id or checkpoint.recipe_root != source.recipe_root
                    or checkpoint.input_sources != source.input_sources):
                continue
            prefix = SimpleNamespace(design=checkpoint, log=log[:index + 1],
                                     budget=RecoveryBudget(), position=None)
            candidate = regenerate(source, log, lambda: None, prefix=prefix,
                                   use_cache=False, preserve_document=False)
            require_valid_structure(candidate)
            return candidate
        except HTTPException as error:
            if error.status_code in {408, 413, 429}:
                raise
            continue
        except (ValueError, KeyError, TypeError, BadGzipFile, EOFError, ZlibError):
            continue
    return replay_prefix(source, log)
