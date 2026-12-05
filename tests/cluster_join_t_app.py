"""Isolated browser fixture: native authoring only, no saved fixture snapshots."""
from fastapi import APIRouter
from backend.api.main import app
from backend.api import state
from backend.api.crud import _design_response_with_geometry
from backend.core.validator import validate_design

router = APIRouter()


@router.post('/api/test/corner-t/source')
def source():
    from tests.test_cluster_join_t import native_source
    design, _, _ = native_source()
    state.load_design(design)
    return _design_response_with_geometry(design, validate_design(design))


@router.get('/api/test/corner-t/audit')
def audit():
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design
    design = Design.model_validate_json(state.get_or_404().model_dump_json())
    return assess_part_history(design, execute=execute, dependencies=dependencies)


app.router.routes[:0] = router.routes
