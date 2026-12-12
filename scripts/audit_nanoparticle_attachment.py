"""Opt-in timing/profiling of an actual owned attachment worker.

Called by the temporary warm-worker audit hook with NADOC_NP_AUDIT_DIR set.
Writes statistics only, never a document or alternative geometry. Stage timings
are inclusive; do not sum nested stages. NADOC_NP_AUDIT_PROFILE=1 adds cProfile.
"""
import cProfile
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch


def audit(run, *arguments):
    from backend.api import part_evaluation_append as append
    from backend.api import nanoparticle_attachment as attachment, part_evaluation_worker as worker
    from backend.core import validator, design_geometry, overhang_root_constraints, atomistic
    from backend.core import nanoparticle_distal_solver as solver

    output = Path(os.environ['NADOC_NP_AUDIT_DIR'])
    if not output.is_absolute() or not output.is_dir():
        raise ValueError('Audit directory must already exist and be absolute')
    phase = ['new_operation']
    stages = {}
    searches = []

    def timed(label, function, *, proof=False):
        def wrapped(*args, **kwargs):
            previous = phase[0]
            if proof:
                phase[0] = 'source_proof'
            key = f'{phase[0]}/{label}'
            start = perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                record = stages.setdefault(key, {'calls': 0, 'seconds': 0.0})
                record['calls'] += 1
                record['seconds'] += perf_counter() - start
                phase[0] = previous
        return wrapped

    def search(*args, **kwargs):
        start = perf_counter()
        result = original_minimize(*args, **kwargs)
        searches.append({'phase': phase[0], 'seconds': perf_counter()-start,
                         'iterations': int(result.nit), 'function_evaluations': int(result.nfev),
                         'success': bool(result.success)})
        return result

    original_minimize = solver.minimize
    profile = cProfile.Profile() if os.environ.get('NADOC_NP_AUDIT_PROFILE') == '1' else None
    with ExitStack() as stack:
        originals = [(design_geometry.fitting_geometry, 'fitting_geometry'),
                     (overhang_root_constraints.overhang_root_bond, 'root_bond'),
                     (atomistic.build_atomistic_model, 'atomistic_model'),
                     (attachment.attach_nanoparticle, 'attach'),
                     (validator.validate_design, 'validation')]
        # Include imported aliases, and patch defining modules so later imports
        # also receive the timer. The original algorithms and arguments run once.
        for original, label in originals:
            wrapped = timed(label, original)
            for name, module in list(sys.modules.items()):
                if name.startswith('backend.') and module is not None:
                    for attribute, value in list(vars(module).items()):
                        if value is original:
                            stack.enter_context(patch.object(module, attribute, wrapped))
        stack.enter_context(patch.object(append, 'assess_part_history',
            timed('history_total', append.assess_part_history, proof=True)))
        stack.enter_context(patch.object(worker, '_result_bytes', timed('result_encoding', worker._result_bytes)))
        stack.enter_context(patch.object(solver, 'minimize', search))
        start = perf_counter()
        if profile:
            profile.enable()
        try:
            return run(*arguments)
        finally:
            if profile:
                profile.disable()
                profile.dump_stats(str(output / f'worker-{os.getpid()}.prof'))
            report = {'worker_seconds': perf_counter()-start, 'cprofile_enabled': bool(profile),
                      'stages': stages, 'searches': searches}
            (output / f'worker-{os.getpid()}.json').write_text(json.dumps(report, indent=2)+'\n')
