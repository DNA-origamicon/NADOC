"""Protocol editor persistence must not alter the executed physics."""
import pytest
from pydantic import ValidationError
from backend.core.simulation_protocol_draft import ProtocolDraft, LoadingProtocolDraft
from backend.core.oxdna_thermal_ramp import ThermalRamp, ramp_stages
from backend.core.oxdna_protocol import build_production_stage
from backend.api.routes_oxdna import TorsionTest, RunRequest


def draft(channel='temperature'):
    return {'version':1,'channel':channel,'segments':[
        {'kind':'hold','value':25,'steps':2000},
        {'kind':'ramp','from':25,'to':80,'steps':3000}]}


def test_roundtrip_aliases_and_parent_request_persistence():
    saved=ProtocolDraft.model_validate(draft()).model_dump()
    assert saved == draft()
    request=RunRequest(thermal_ramp=ThermalRamp(protocol_draft=draft()))
    reopened=RunRequest.model_validate_json(request.model_dump_json())
    assert reopened.thermal_ramp.protocol_draft.model_dump() == draft()
    loading=draft('rotation')
    request=RunRequest(torsion=TorsionTest(target=10,protocol_draft=loading))
    assert RunRequest.model_validate_json(request.model_dump_json()).torsion.protocol_draft.model_dump() == loading


@pytest.mark.parametrize('change',[
    {'segments':[]}, {'version':2}, {'channel':'unknown'},
    {'segments':[{'kind':'hold','value':float('nan'),'steps':2000}]},
    {'segments':[{'kind':'hold','value':25,'steps':1000.5}]},
    {'segments':[{'kind':'ramp','from':25,'to':-274,'steps':2000}]},
    {'segments':[{'kind':'sine','offset':25,'amplitude':10,'cycles':1,'steps':2000}]},
])
def test_rejects_invalid_temperature_protocols(change):
    with pytest.raises(ValidationError): ProtocolDraft.model_validate({**draft(),**change})


def test_loading_supports_cycles_but_cannot_accept_temperature_channel():
    value={'version':1,'channel':'torque','segments':[{'kind':'sine','offset':0,'amplitude':20,'cycles':2,'steps':2000}]}
    assert LoadingProtocolDraft.model_validate(value).model_dump()==value
    with pytest.raises(ValidationError):LoadingProtocolDraft.model_validate(draft())
    with pytest.raises(ValidationError):ThermalRamp(protocol_draft=draft('torque'))


def test_temperature_draft_never_changes_executed_stages():
    stage=build_production_stage(steps=2000)
    old=ThermalRamp(start_c=20,end_c=30,step_c=5,block_steps=10000)
    edited=ThermalRamp(**old.model_dump(exclude={'protocol_draft'}),protocol_draft=draft())
    a=ramp_stages(stage,old);b=ramp_stages(stage,edited)
    assert [(x.temperature,x.steps,x.dt,x.thermostat,x.seed) for x in a]==[(x.temperature,x.steps,x.dt,x.thermostat,x.seed) for x in b]
    assert all(s.thermal_ramp['protocol_draft']==draft() for s in b)


def test_metadata_only_save_reopens_without_rewriting_simulation_files(tmp_path,monkeypatch):
    import asyncio
    from backend.api import routes_oxdna as routes
    from backend.core.oxdna_job import OxdnaJob,new_oxdna_job
    original={'mode':'rotation','target':10,'axis':'auto','drive':[]}
    config={'kind':'run','torsion':original,'steps':2000}
    job=new_oxdna_job('protocol draft',[build_production_stage(steps=2000).to_status()],parent_job_id='parent',run_config=config)
    job.save(tmp_path)
    path=job.job_dir(tmp_path)/'torsion_forces.txt';path.write_text('existing force input')
    monkeypatch.setattr(routes,'_load_job',lambda _:job)
    monkeypatch.setattr(routes,'_workspace',lambda:tmp_path)
    monkeypatch.setattr(routes,'is_running',lambda _:False)
    result=asyncio.run(routes.update_oxdna_job_settings(job.job_id,{'torsion':{**original,'protocol_draft':draft('rotation')}}))
    assert result['run_config']['torsion']['target']==10
    assert OxdnaJob.load(job.job_id,tmp_path).run_config['torsion']['protocol_draft']==draft('rotation')
    assert path.read_text()=='existing force input'
    assert job.stages[0].steps==2000
