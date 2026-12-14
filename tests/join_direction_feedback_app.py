"""Isolated UI precheck fixtures; recorded source construction, no Join solve."""
from typing import Literal
from fastapi import APIRouter
from backend.api.main import app
from backend.api import state
from backend.api.crud import _design_response_with_geometry
from backend.core.validator import validate_design

router = APIRouter()


@router.post('/api/test/join-direction/source')
def source(shape: Literal['hc3', 'hex'] = 'hc3'):
    from backend.api import headless_build as hb
    from backend.core.models import LatticeType, Design
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from tests.test_join_direction_feedback import native_hc3_source
    from tests.test_join_honeycomb import native_source

    with hb.scratch_session(LatticeType.HONEYCOMB):
        design, _, _ = native_hc3_source() if shape == 'hc3' else native_source('hex')
        reopened = Design.model_validate_json(design.model_dump_json())
        proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
        if proof['status'] != 'verified':
            raise ValueError(f'AGENT_PROCESS_REQUIRED: {proof}')
    state.load_design(reopened)
    return {**_design_response_with_geometry(reopened, validate_design(reopened)),
            'fixture_history': proof['status']}


app.router.routes[:0] = router.routes
