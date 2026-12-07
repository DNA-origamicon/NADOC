"""Validated preview ownership, cache demotion protection, and actual Apply."""
import asyncio
import json
import pytest
from backend.api import headless_build as hb, state, corner_background as jobs
from backend.api.routes_corner import CreateCornerRequest, preview_corner, create_corner
from backend.library import corner_runtime_store as cache
from tests.conftest import SIX_HB_CELLS


@pytest.mark.slow
def test_validated_preview_apply_and_reopen_reuse_exact_geometry(monkeypatch):
    from backend.core.models import LatticeType, Design
    from backend.core.part_history_contract import assess_part_history
    from backend.api.part_proof_commands import execute, dependencies
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(SIX_HB_CELLS, 168, lattice=LatticeType.HONEYCOMB, separate_fresh_extrusions=False)
        source, revision = state.copy_for_persist()
        body = CreateCornerRequest(cluster_id=source.cluster_transforms[0].id, position_bp=84,
            angle_deg=90, direction_deg=0, expected_design_id=source.id, expected_revision=revision)
        response = preview_corner(body)
        async def collect():
            return [json.loads(row) async for row in response.body_iterator]
        events = asyncio.run(collect())
        assert events[-1]['score']['geometry_valid'] is True
        assert state.get_or_404().model_dump() == source.model_dump()
        ready = next(row for row in events if row['type']=='ready')
        def forbidden(*a, **k):
            raise AssertionError('Validated handoff launched another solver')
        monkeypatch.setattr(jobs, 'Thread', forbidden)
        result = create_corner(body.model_copy(update={'preview_token':ready['preview_token']}))
        assert result['corner']['reused_validated_geometry'] is True
        assert result['corner_background']['status'] == 'validated'
        design = state.get_or_404()
        reopened = Design.model_validate_json(design.model_dump_json())
        assert assess_part_history(reopened, execute=execute, dependencies=dependencies)['status'] == 'verified'
        assert cache.key_for(reopened) == cache.key_for(design)
        value = cache.load(cache.key_for(design))
        assert value['elapsed_seconds'] > 0
        assert result['nucleotides'] == value['geometry']['nucleotides']
        assert jobs.display(reopened)['nucleotides'] == result['nucleotides']
        model = cache.validated_model(reopened)
        assert model is not None
        from scripts.study_corner_angle_library import audit
        assert audit(reopened, model)['passed']
        from backend.library.corner_validated_result import geometry_for_apply
        changed = reopened.model_copy(deep=True)
        changed.helices[0].length_bp += 1
        assert geometry_for_apply(changed) is None


def test_late_failed_worker_cannot_demote_validated_cache_or_status(monkeypatch):
    from backend.core.part_history_contract import create_empty_part
    design = create_empty_part('cache ownership', 'SQUARE')
    key = cache.key_for(design)
    cache.save(key, dict(status='validated', geometry={'nucleotides':['checked']}))
    cache.save(key, dict(status='issues', geometry={'nucleotides':['stale']}))
    assert cache.load(key)['geometry']['nucleotides'] == ['checked']
    monkeypatch.setattr(jobs, 'applies', lambda _: True)
    jobs._errors[key] = dict(status='issues', detail='late old failure')
    try:
        assert jobs.inspect(design)['corner_background']['status'] == 'validated'
        assert jobs.display(design)['corner_background']['status'] == 'validated'
    finally:
        jobs._errors.pop(key, None)


def test_failed_geometry_cannot_publish_or_handoff():
    from backend.library.corner_validated_result import publish, geometry_for_apply
    from backend.core.part_history_contract import create_empty_part
    design = create_empty_part('bad preview', 'SQUARE')
    with pytest.raises(ValueError, match='Unvalidated'):
        publish(design, None, {'passed':False}, {})
    assert geometry_for_apply(design) is None


def test_library_loads_angles_from_recorded_corner_children():
    from backend.library.corner_preview_library import corner_angles
    from types import SimpleNamespace
    # command_rows is the existing native-history iterator; test selection at
    # its boundary without inventing an authored feature or molecular fixture.
    from unittest.mock import patch
    design = SimpleNamespace(feature_log=[SimpleNamespace(children=[])])
    with patch('backend.core.part_history_proof.command_rows', return_value=[
            ('one','corner',{'angle_deg':45}),('two','corner',{'angle_deg':90}),
            ('three','unrelated',{'angle_deg':150})]):
        assert corner_angles(design) == {45,90}

@pytest.mark.slow
def test_background_missing_library_uses_native_fallback(monkeypatch, tmp_path):
    from tests.test_corner_library_preview import candidate
    from backend.api.corner_background_worker import CornerBackgroundWorker
    from time import monotonic
    monkeypatch.setenv('NADOC_CORNER_PREVIEW_LIBRARY', str(tmp_path/'missing-library'))
    cache.runtime_version.cache_clear()
    design = candidate(); key = cache.key_for(design)
    worker = CornerBackgroundWorker(design, key)
    started = monotonic()
    try:
        worker.start()
        while not worker.wait(.1):
            assert monotonic()-started < 90
        assert worker.result()['corner_status'] == 'validated'
        value = cache.load(key)
        assert value['provenance']['method'] == 'native-fallback'
        assert value['validation_scope'] == 'seams-and-whole-v1'
    finally:
        worker.close()
        cache.runtime_version.cache_clear()
