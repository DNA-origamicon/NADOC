"""Opt-in wall-clock observations in the isolated app; no altered execution."""
from functools import wraps
import gc
import json
import os
from pathlib import Path
from threading import get_ident, local
from time import perf_counter, thread_time


def install():
    from backend.api import (state, part_evaluation_jobs, part_evaluation_candidate,
                             attachment_local_update, part_occupancy_state)
    from backend.core import part_recipe_publication

    worker_report = Path(os.environ['NADOC_ATTACHMENT_EXPERIMENT_REPORT'])
    output = worker_report.with_name(worker_report.stem.removesuffix('-worker') + '-host.json')
    rows = []
    collections = []
    started_at = perf_counter()
    contexts = local()

    def observe_collection(phase, info):
        if phase == 'start':
            contexts.collection_start = (perf_counter(), thread_time())
        elif (started := getattr(contexts, 'collection_start', None)) is not None:
            ended, cpu = perf_counter(), thread_time()
            collections.append({'generation': info['generation'], 'collected': info['collected'],
                'uncollectable': info['uncollectable'], 'thread_id': get_ident(),
                'parent_phase': getattr(contexts, 'phase', None),
                'started_ms': (started[0] - started_at) * 1000,
                'ended_ms': (ended - started_at) * 1000,
                'ms': (ended - started[0]) * 1000, 'thread_cpu_ms': (cpu - started[1]) * 1000})
            contexts.collection_start = None

    # Observation only: retain the interpreter's normal thresholds and policy.
    # The isolated application owns this observer until its process exits.
    gc.callbacks.append(observe_collection)

    def observe(module, name):
        original = getattr(module, name)

        @wraps(original)
        def measured(*args, **kwargs):
            started, cpu = perf_counter(), thread_time()
            parent = getattr(contexts, 'phase', None)
            phase = contexts.phase = f'{module.__name__}.{name}'
            try:
                return original(*args, **kwargs)
            finally:
                ended, cpu_ended = perf_counter(), thread_time()
                contexts.phase = parent
                rows.append({'phase': phase, 'parent_phase': parent, 'thread_id': get_ident(),
                    'started_ms': (started - started_at) * 1000,
                    'ended_ms': (ended - started_at) * 1000,
                    'ms': (ended - started) * 1000, 'thread_cpu_ms': (cpu_ended - cpu) * 1000})
                if module is part_evaluation_jobs and name == 'commit':
                    output.write_text(json.dumps({'phases': rows, 'garbage_collections': collections,
                        'note': 'Nested inclusive timings; do not sum all rows. Start/end clocks and thread identities disambiguate concurrent work. GC policy is unchanged.'}, indent=2) + '\n')
        setattr(module, name, measured)

    for module, names in (
        (state, ('capture_design_for_evaluation', '_snapshot_copy', 'set_design')),
        (part_evaluation_candidate, ('decode_candidate',)),
        (part_recipe_publication, ('preserve_document_state',)),
        (attachment_local_update, ('restore_prefix', 'design_patch', 'prepare')),
        (part_occupancy_state, ('prepare',)),
        (part_evaluation_jobs, ('start', 'commit')),
    ):
        for name in names:
            observe(module, name)
