"""Identity placement must not double the cost of loop geometry responses."""
from fastapi.testclient import TestClient
from backend.api.main import app
from backend.api import doc_context, state
from backend.api.headless_build import scratch_session
from tests.test_strand_loops import process, params


def test_identity_cluster_does_not_recompute_straight_geometry(monkeypatch):
    from backend.api import crud
    p = process()
    p.append('strand-loop-set', params(p.design.strands[0], 6), 'Add loop')
    assert p.design.cluster_transforms
    with scratch_session():
        state.load_design(p.design)
        def redundant(*args, **kwargs):
            raise AssertionError('Identity placement recomputed straight geometry')
        monkeypatch.setattr(crud, '_positions_for_design', redundant)
        response = TestClient(app).get('/api/design/geometry', headers={
            'X-NADOC-Doc': doc_context.get_current_doc(),
        })
        assert response.status_code == 200
        body = response.json()
        assert len(body['nucleotides']) == 48
        assert 'straight_positions_by_helix' not in body


def test_corner_bevel_reuse_excludes_strand_owned_loops():
    from backend.core.corner_projection_reuse import _simple
    from backend.core.bevel_geometry_cache import axes_key, material_key
    p = process()
    p.append('strand-loop-set', params(p.design.strands[0], 6), 'Add loop')
    assert not _simple(p.design)
    assert axes_key(p.design) is None
    assert material_key(p.design) is None
