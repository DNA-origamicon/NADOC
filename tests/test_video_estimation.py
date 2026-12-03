"""Streaming estimates must include preparation and keep incompatible evidence apart."""
import uuid
import pytest
from backend.video.models import VideoSpec, estimate
from backend.video.calibration import calibrated_estimate
from backend.video.pipeline_timing import observe_pipeline
from backend.video import store


def spec():
    return VideoSpec(document={'name':'DNA'}, animation={'keyframes':[{'hold_duration_s':40}]},
                     appearance={'pathTraceSamples':256,'pathTracing':True,'pathTraceExportBackend':'optix'},
                     renderer='dedicated', width=2560,height=1440,fps=60,frame_count=2400)


def test_dedicated_non_em_uses_streaming_reference_not_em_pilot():
    s=spec(); result=estimate(s,.89,'RTX 4090')
    assert result['frame_seconds']==max(result['render_frame_seconds'],result['prepare_frame_seconds'])
    assert result['cost'] < 5
    assert not result['calibrated']
    assert 'non-EM' in result['basis']
    high=estimate(s.model_copy(update={'appearance':{**s.appearance,'pathTraceSamples':512}}),.89,'RTX 4090')
    assert high['prepare_frame_seconds']==result['prepare_frame_seconds']
    em=estimate(s.model_copy(update={'em':{'wavelength_nm':520}}),.89,'RTX 4090')
    assert em['frame_seconds']>100


def test_pipeline_timing_includes_waits_and_resets_on_restart():
    job={};receipt={'streaming':True,'completed_frames':1,'updated_at':100}
    job.update(observe_pipeline(job,receipt))
    assert observe_pipeline(job,{**receipt,'completed_frames':4,'updated_at':118})=={}
    measured=observe_pipeline(job,{**receipt,'completed_frames':11,'updated_at':160})
    assert measured['pipeline_frame_seconds']==6
    assert observe_pipeline(job,{**receipt,'streaming':False})=={}
    assert observe_pipeline(job,{**receipt,'updated_at':90})['pipeline_baseline']['time']==90


def test_active_matching_job_updates_quote_without_marking_complete(tmp_path,monkeypatch):
    monkeypatch.setenv('NADOC_WORKSPACE',str(tmp_path))
    s=spec();jid=uuid.uuid4().hex;store.create(s,{'rate':.89,'estimate':{}},'NVIDIA RTX 4090',3,jid)
    store.update(jid,status='rendering',created_at=100,timing_target='runpod',
                 progress={'streaming':True,'completed_frames':200,'updated_at':1100})
    result=calibrated_estimate(s,.89,'NVIDIA RTX 4090')
    assert result['frame_seconds']==5
    assert result['reference_job_id']==jid and result['measured_frames']==200
    assert result['planning_cost']==pytest.approx(result['cost']*1.5)
    assert result['projected'] and not result['calibrated']
    assert store.read(jid)['status']=='rendering'
    assert 'reference_job_id' not in calibrated_estimate(s,.89,'NVIDIA RTX 5090')
    other=s.model_copy(update={'width':1920})
    assert 'reference_job_id' not in calibrated_estimate(other,.89,'NVIDIA RTX 4090')
    store.update(jid,status='completed')
    assert calibrated_estimate(s,.89,'NVIDIA RTX 4090')['reference_job_id']==jid
    store.update(jid,timing_target='local')
    assert 'reference_job_id' not in calibrated_estimate(s,.89,'NVIDIA RTX 4090')
