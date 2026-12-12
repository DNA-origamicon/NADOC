"""Wall-clock observations of the real attachment worker, without bypasses."""
from functools import wraps
from time import perf_counter
from unittest.mock import patch


def install(stack):
    from backend.api import (state, part_attachment_append, part_np_fitting_commands,
                             nanoparticle_attachment, part_evaluation)
    from backend.core import validator

    rows = []

    def observe(module, name):
        original = getattr(module, name)

        @wraps(original)
        def measured(*args, **kwargs):
            started = perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                rows.append({'phase': f'{module.__name__}.{name}',
                             'ms': (perf_counter() - started) * 1000})

        stack.enter_context(patch.object(module, name, measured))

    for module, names in (
        (state, ('encode_design_snapshot',)),
        (part_attachment_append, ('append_live_attachment',)),
        (part_np_fitting_commands, ('_source', 'prepare_command', 'evaluate')),
        (nanoparticle_attachment, ('attach_nanoparticle',)),
        (part_evaluation, ('evaluate',)),
        (validator, ('validate_design',)),
    ):
        for name in names:
            observe(module, name)
    return rows
