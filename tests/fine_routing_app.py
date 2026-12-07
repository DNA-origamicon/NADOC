"""Read-only fixture inputs and real native mutations for the editor benchmark."""
import gzip
import gc
import os
from time import perf_counter
from pathlib import Path

from fastapi import APIRouter
from backend.api.main import app
from backend.api import crud, state
from backend.core.models import Design
from scripts.benchmark_fine_routing import selections

# Detached compute services outlive API processes. Point the real client at an
# empty owned directory so a CAD benchmark cannot reuse the user's SSH session.
from backend.core import cluster_ssh
from backend.core.alpine_worker import WorkerClient
cluster_ssh._MANAGER = WorkerClient(Path(os.environ['NADOC_T_JOIN_E2E_ROOT'])/'alpine-worker')

router = APIRouter()


@router.post('/api/test/fine-routing/source')
def source(case: str):
    if case not in {'seamless6', 'hcjoin', 'hcjoin-seamed'}:
        raise ValueError('Unknown benchmark case')
    path = Path(os.environ['NADOC_FINE_INPUT_DIR'])/case/'recorded-process.json.gz'
    design = Design.model_validate_json(gzip.decompress(path.read_bytes()))
    state.load_design(design)
    result = crud.update_metadata(crud.MetadataUpdateRequest(name='__e2e__fine_' + case))
    nick, xo_id, place = selections(state.get_or_404())
    return {**result, 'benchmark': {'nick': nick, 'crossover_id': xo_id, 'place': place}}


@router.get('/api/test/fine-routing/profile')
def profile_geometry():
    import cProfile
    from scripts.benchmark_fine_routing import profile_rows
    profile = cProfile.Profile()
    response = profile.runcall(crud.get_geometry, apply_deformations=True, helix_ids=None, measured_positioning=True)
    return {'profile': profile_rows(profile), 'bytes': len(response.body)}


@router.get('/api/test/fine-routing/audit')
def audit():
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    reopened = Design.model_validate_json(state.get_or_404().model_dump_json())
    proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
    return {**proof, 'undo_steps': len(state._session().history), 'undo_limit': state.MAX_UNDO_STEPS}



# Observation only: locate slow HTTP intervals and cyclic-GC pauses without
# changing the native command, collector settings, or response content.
_gc_starts = {}
_events = []


@router.get('/api/test/fine-routing/metrics')
def metrics():
    return list(_events)


def _gc_event(phase, info):
    generation = info['generation']
    if phase == 'start':
        _gc_starts[generation] = perf_counter()
    elif generation in _gc_starts:
        started = _gc_starts.pop(generation)
        elapsed = (perf_counter() - started) * 1000
        if elapsed > 10:
            _events.append({'kind': 'gc', 'generation': generation, 'start': started, 'ms': elapsed})


gc.callbacks.append(_gc_event)


class RequestTimings:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        started = perf_counter()
        try:
            await self.app(scope, receive, send)
        finally:
            _events.append({'kind': 'http', 'path': scope['path'], 'start': started,
                            'ms': (perf_counter() - started) * 1000})


app.add_middleware(RequestTimings)
app.router.routes[:0] = router.routes
