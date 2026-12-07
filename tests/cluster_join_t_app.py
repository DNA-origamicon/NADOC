"""Isolated browser fixture: native authoring only, no saved fixture snapshots."""
from fastapi import APIRouter
from backend.api.main import app
from backend.api import state
from backend.api.crud import _design_response_with_geometry
from backend.core.validator import validate_design

router = APIRouter()


@router.post('/api/test/corner-t/source')
def source(joined_angle: float | None = None):
    import os
    from backend.api import headless_build as hb
    from backend.api.doc_context import _skip_geometry
    from backend.core.models import LatticeType
    token = _skip_geometry.set(True)
    try:
        if os.environ.get('NADOC_T_JOIN_HONEYCOMB') == '1':
            from tests.test_join_honeycomb import native_source
            with hb.scratch_session(LatticeType.HONEYCOMB):
                if joined_angle is None:
                    design, _, _ = native_source()
                else:
                    from tests.test_join_honeycomb_routing import joined
                    design = joined(joined_angle)
            state.load_design(design)
            return _design_response_with_geometry(design, validate_design(design))
        with hb.scratch_session(LatticeType.SQUARE):
            design = hb.create_bundle([(r, c) for r in range(4) for c in range(4)], 96,
                lattice=LatticeType.SQUARE, name='__e2e__corner_t')
            side = design.cluster_transforms[0].id
            hb.rename_cluster(side, 'Crossbar')
            design = hb.extrude_segment([(r + 6, c) for r in range(4) for c in range(4)], 64, 0)
            end = next(c.id for c in design.cluster_transforms if c.id != side)
            design = hb.rename_cluster(end, 'Stem').model_copy(deep=True)
    finally:
        _skip_geometry.reset(token)
    state.load_design(design)
    return _design_response_with_geometry(design, validate_design(design))


@router.get('/api/test/corner-t/audit')
def audit():
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design
    design = Design.model_validate_json(state.get_or_404().model_dump_json())
    return assess_part_history(design, execute=execute, dependencies=dependencies)


@router.post('/api/test/corner-t/saved-hc-control')
def saved_hc_control():
    """Read an existing native .nadoc for display regression; never overwrite it."""
    from pathlib import Path
    from backend.core.models import Design
    path = Path(__file__).resolve().parents[1] / 'workspace/Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg - scaffold routed.nadoc'
    design = Design.model_validate_json(path.read_text())
    state.load_design(design)
    return _design_response_with_geometry(design, validate_design(design))


app.router.routes[:0] = router.routes
