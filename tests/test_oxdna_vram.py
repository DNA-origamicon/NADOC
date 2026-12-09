"""Allocation oracles from upstream CUDA code, and job-specific preview boundaries."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from backend.core.oxdna_vram import estimate_vram, upstream_buffers
from backend.api import oxdna_vram_preview as api


def test_dense_cell_capacity_and_neighbor_clamps():
    # A deliberately degenerate numeric array exercises capacity clamping, not a molecule.
    result = upstream_buffers(np.zeros((512,3)), [100]*3)
    assert result['cell_sides'] == [11]*3
    assert result['cell_capacity'] == 513
    assert result['neighbor_capacity'] == 511
    assert result['cell_mib'] == 4*1331*514/1024**2
    assert result['neighbor_edge_mib'] == (12*512*511+8*512+4)/1024**2


def test_external_force_buffers_scale_with_system_not_number_of_traps():
    positions = np.arange(2048*3).reshape(-1,3) % 100
    plain = estimate_vram(positions, [100]*3)
    anchored = estimate_vram(positions, [100]*3, external_forces=True)
    assert anchored['buffers']['external_force_mib'] == 1200*2048/1024**2
    assert anchored['planning_mib'] >= anchored['estimated_peak_mib'] > plain['estimated_peak_mib']


def test_periodic_cell_indexing_and_conditions():
    p = np.arange(2048*3).reshape(-1,3) % 64
    assert upstream_buffers(p,[64]*3) == upstream_buffers(p+64,[64]*3)
    ordinary = upstream_buffers(p,[64]*3)
    low_salt = upstream_buffers(p,[64]*3,salt_m=.15)
    assert low_salt['cutoff'] > ordinary['cutoff']
    with pytest.raises(ValueError):
        upstream_buffers(p,[0]*3)
    with pytest.raises(ValueError):
        upstream_buffers(p,[64]*3,salt_m=float('nan'))


def test_portable_empirical_evidence_covers_size_shape_forces_and_holdout():
    data=json.loads(Path('backend/core/oxdna_vram_calibration.json').read_text())
    rows=data['records']
    assert len(rows)==40
    assert {r['n_particles'] for r in rows} >= {512,1024,2048,4096,8192,16384,32768}
    assert data['allocation_counts_matched'] == 40
    assert data['max_relative_error'] < .03
    assert all(r['planning_mib'] >= r['peak_process_mib'] and r['sample_count'] >= 2 for r in rows)
    equal_size=[r['peak_process_mib'] for r in rows if r['n_particles']==16384 and r['external_forces']]
    assert max(equal_size)-min(equal_size) > 300  # particle-only linear sizing is disproven


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    from backend.api import routes_oxdna
    from backend.core.oxdna_job import OxdnaJob
    monkeypatch.setattr(routes_oxdna,'_workspace',lambda:tmp_path)
    monkeypatch.setattr(OxdnaJob,'load',lambda *args:SimpleNamespace(job_id='job',job_dir=lambda _:tmp_path))
    (tmp_path/'topology.top').write_text('2 1\n1 A 1 -1\n1 T -1 0\n')
    (tmp_path/'conf.dat').write_text('t=0\nb=10 10 10\nE=0 0 0\n1 1 1\n1 1 2\n')
    (tmp_path/'stages_spec.json').write_text(json.dumps([{'backend':'CUDA','interaction':'DNA2','temperature':'296K','external_forces':True}]))
    return tmp_path


def test_prepared_preview_and_edited_conditions(prepared):
    base=api.preview(api.VramPreviewRequest(oxdna_job_id='job'))
    assert base['available'] and base['n_particles']==2
    changed=api.preview(api.VramPreviewRequest(oxdna_job_id='job',memory_stages=[
        {'backend':'CUDA','temperature':'85C','salt_concentration':.15}]))
    assert changed['buffers']['cutoff'] > base['buffers']['cutoff']
    assert changed['conditions_measured'] is False


def test_unmeasured_models_do_not_claim_zero_vram(prepared):
    for variant in ('adaptive-memory','dnanm'):
        assert not api.preview(api.VramPreviewRequest(oxdna_job_id='job',engine_variant=variant))['available']
    req=api.VramPreviewRequest(oxdna_job_id='job',memory_stages=[{'backend':'CUDA','interaction_type':'DNANM'}])
    assert not api.preview(req)['available']
    req.memory_stages=[]
    assert not api.preview(req)['available']
    req.memory_stages=[{'backend':'CPU'}]
    assert api.preview(req)['planning_mib']==0
    assert not api.preview(api.VramPreviewRequest())['available']


def test_temperature_conversion():
    assert api.temperature_k('25C') == 298.15
    assert api.temperature_k('296K') == 296
    assert api.temperature_k(.1) == 300
    with pytest.raises(ValueError):
        api.temperature_k('NaNK')


def test_nondefault_memory_settings_are_not_silently_quoted(prepared):
    for key,value in [('backend_precision','double'),('use_edge',False),('verlet_skin',.4),('use_barostat',True)]:
        req=api.VramPreviewRequest(oxdna_job_id='job',memory_stages=[{'backend':'CUDA',key:value}])
        assert not api.preview(req)['available']
