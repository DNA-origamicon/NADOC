"""Executable protocol contracts: signed forces, exact budgets and resume phase."""
from dataclasses import replace
import numpy as np
import pytest
from backend.core.oxdna_schedule import pieces, command, stages, validate_stage_edits
from backend.core.oxdna_protocol import build_production_stage
from backend.core.oxdna_thermal_ramp import ThermalRamp, ramp_stages, reset_copy
from backend.core.oxdna_torsion import TorsionFixture, forces_text, TORQUE_UNIT
from backend.core.oxdna_torsion_metrics import measure_frame
from backend.core.simulation_protocol_draft import ProtocolDraft, draft_only_update
from backend.api.routes_oxdna import TorsionTest


def protocol(channel, rows, **extra):
    return dict(version=1, enabled=True, channel=channel, segments=rows, **extra)


def fixture(mode='tangential'):
    return TorsionFixture(mode=mode,steps=2000,target=0,clamp_stiffness=20,drive_stiffness=5,
        checkpoint_sha256='test',axis=[0,0,1],center=[0,0,0],box=[40]*3,
        clamp_indices=[],drive_indices=[0,1],clamp_positions=[],clamp_images=[],
        drive_positions=[[8,0,0],[-8,0,0]],drive_images=[[0,0,0]]*2,drive_forces=[[0,0,0]]*2)


def test_compilation_exact_duration_sine_sampling_and_signed_phase():
    p=protocol('torque',[dict(kind='sine',steps=1001,offset=0,amplitude=30,cycles=1)],update_steps=40)
    result=pieces(ProtocolDraft.model_validate(p))
    assert len(result)==32
    assert sum(x['steps'] for x in result)==1001
    assert max(x['steps'] for x in result)<=40
    assert result[8]['start']==pytest.approx(30,abs=.001)
    assert result[24]['start']==pytest.approx(-30,abs=.001)
    assert result[-1]['end']==pytest.approx(0,abs=1e-12)
    with pytest.raises(ValueError,match='32 simulation steps'):
        ProtocolDraft.model_validate({**p,'segments':[{**p['segments'][0],'cycles':100}]})
    with pytest.raises(ValueError,match='2048'):
        ProtocolDraft.model_validate({**p,'update_steps':1,'segments':[{**p['segments'][0],'steps':3000}]})


def test_temperature_schedule_copies_keep_generated_steps_and_velocities():
    p=protocol('temperature',[dict(kind='ramp',steps=1001,**{'from':25,'to':40}),dict(kind='hold',steps=2000,value=40)],update_steps=500)
    cfg=ThermalRamp(protocol_draft=p)
    specs=ramp_stages(build_production_stage(steps=1000),cfg)
    assert [s.temperature for s in specs]==['298.15K','305.65K','313.15K','313.15K']
    assert sum(s.steps for s in specs)==3001
    assert all(not s.refresh_vel for s in specs)
    assert reset_copy(specs,{'thermal_ramp':cfg.model_dump()})==specs
    assert all(s.steps%s.print_conf_interval_override==0 for s in specs)


def test_native_force_and_metric_agree_through_zero_and_resume():
    p=pieces(protocol('torque',[dict(kind='ramp',steps=2000,**{'from':20,'to':-20})]))[0]
    f=fixture()
    text=forces_text(f,1500,p)
    blocks=[dict(line.split(' = ') for line in b.strip().splitlines()) for b in text.split('{\n')[1:] for b in [b.split('}')[0]]]
    forces=np.array([float(b['F0'])*np.fromstring(b['dir'],sep=',') for b in blocks])
    assert np.cross(f.drive_positions,forces).sum(axis=0)[2]*TORQUE_UNIT==pytest.approx(-10)
    rates=np.array([float(b['rate'])*np.fromstring(b['dir'],sep=',') for b in blocks])
    assert np.cross(f.drive_positions,forces+500*rates).sum(axis=0)[2]*TORQUE_UNIT==pytest.approx(-20)
    row=measure_frame(f,1500,np.array(f.drive_positions),command(p,1500))
    assert row['command']==-10
    assert row['applied_torque_pn_nm']==pytest.approx(-10)
    rotation=replace(f,mode='rotation')
    text=forces_text(rotation,1500,{**p,'channel':'rotation'})
    assert float(text.split('base = ')[1].splitlines()[0])==pytest.approx(np.deg2rad(-10))
    assert float(text.split('rate = ')[1].splitlines()[0])==pytest.approx(np.deg2rad(-.02))


def test_activation_rebuilds_and_rejects_unit_mismatch_and_manual_budget_edits():
    p=protocol('torque',[dict(kind='hold',steps=2000,value=10)])
    before={'torsion':dict(mode='tangential',target=0)}
    after={'torsion':{**before['torsion'],'protocol_draft':p}}
    assert draft_only_update(before,after) is None
    assert draft_only_update(after,{'torsion':{**after['torsion'],'protocol_draft':{**p,'enabled':False}}}) is None
    with pytest.raises(ValueError,match='units'):
        TorsionTest(mode='rotation',target=0,protocol_draft=p)
    specs=stages(build_production_stage(steps=2000),p)
    with pytest.raises(ValueError,match='protocol editor'):
        validate_stage_edits(specs,{specs[0].name:{'steps':3000}})


def test_schedule_regeneration_preserves_saved_physics_and_handles_deactivation():
    from backend.core.oxdna_schedule import preserve_loading_physics
    p=protocol('rotation',[dict(kind='hold',value=5,steps=1001)])
    old=build_production_stage(steps=2000)
    old.dt=.001;old.thermostat='langevin';old.diff_coeff=.5
    compiled=preserve_loading_physics(stages(build_production_stage(steps=1000),p),[old])
    assert compiled[0].dt==.001 and compiled[0].diff_coeff==.5
    assert compiled[0].steps==1001 and not compiled[0].refresh_vel
    assert compiled[0].steps%compiled[0].print_conf_interval_override==0
    disabled=preserve_loading_physics([build_production_stage(steps=3000)],compiled)
    assert disabled[0].protocol is None and disabled[0].steps==3000
    assert disabled[0].dt==.001
    dense=replace(compiled[0],print_conf_interval_override=1,print_energy_every_override=1)
    new=stages(build_production_stage(steps=3000),protocol('rotation',[dict(kind='hold',value=2,steps=3000)]))
    rebuilt=preserve_loading_physics(new,[dense])[0]
    assert rebuilt.print_conf_interval_override>1 and rebuilt.print_energy_every_override>1
    from backend.core.oxdna_protocol import assign_stage_seeds
    seeded=assign_stage_seeds([new[0],replace(new[0],name='2_loading')],101)
    assert [s.seed for s in preserve_loading_physics(seeded,[replace(dense,seed=55)])]==[101,102]


def test_archived_metrics_recover_cumulative_phase_and_discard_truncated_tail(tmp_path,monkeypatch):
    import backend.core.oxdna_torsion_metrics as metrics
    (tmp_path/'trajectory.r1.dat').touch()
    (tmp_path/'input.r1.txt').write_text('# nadoc_banked_steps = 0\n')
    (tmp_path/'input.txt').write_text('# nadoc_banked_steps = 500\n')
    monkeypatch.setattr(metrics,'_sample_frames',lambda directory,count,filename: iter(
        [(0,None,None),(500,None,None),(1000,None,None)] if filename=='trajectory.r1.dat' else [(0,None,None),(200,None,None)]))
    assert [step for step,_,_ in metrics._attempt_frames(tmp_path,2,500)]==[0,500,500,700]


def test_native_checkpoint_health_measures_every_particle_bond_and_periodic_images(tmp_path):
    from backend.core.oxdna_checkpoint_bonds import native_backbone_health
    top=tmp_path/'topology.top';conf=tmp_path/'last_conf.dat'
    # Three consecutive particles; the middle particle may be an insertion copy.
    # Collapsing it would incorrectly measure a 1.5-unit bond from first to last.
    top.write_text('3 1\n1 A -1 1\n1 A 0 2\n1 A 1 -1\n')
    def frame(xs):
        conf.write_text('t = 0\nb = 10 10 10\nE = 0 0 0\n'+''.join(f'{x} 0 0 1 0 0 0 0 1 0 0 0 0 0 0\n' for x in xs))
    frame([9.5,.25,1.])
    longest,over=native_backbone_health(conf,top,1.0064)
    assert longest==pytest.approx(.75) and over==0
    frame([9.5,.25,1.75])
    longest,over=native_backbone_health(conf,top,1.0064)
    assert longest==pytest.approx(1.5) and over==1
    conf.write_text('broken')
    with pytest.raises(ValueError):native_backbone_health(conf,top,1.0064)


def test_metrics_cover_all_stages_and_do_not_report_static_ratio_for_ramps(tmp_path,monkeypatch):
    import json
    from dataclasses import asdict
    from types import SimpleNamespace
    import backend.core.oxdna_torsion_metrics as metrics
    from backend.core.oxdna_torsion import save_fixture
    p=protocol('torque',[dict(kind='hold',value=10,steps=1000),dict(kind='ramp',steps=1000,**{'from':10,'to':-10})])
    specs=stages(build_production_stage(steps=1000),p)
    (tmp_path/'stages_spec.json').write_text(json.dumps([asdict(s) for s in specs]))
    save_fixture(tmp_path,fixture())
    (tmp_path/'topology.top').write_text('2 2\n1 A -1 -1\n2 A -1 -1\n')
    def frame(step):
        return f't = {step}\nb = 40 40 40\nE = 0 0 0\n8 0 0 1 0 0 0 0 1\n-8 0 0 1 0 0 0 0 1\n'
    (tmp_path/'conf.dat').write_text(frame(0))
    for s in specs:
        (tmp_path/s.name).mkdir()
        (tmp_path/s.name/'trajectory.dat').write_text(frame(0)+frame(500)+frame(1000))
    design=SimpleNamespace(helices=[],cluster_transforms=[])
    monkeypatch.setattr(metrics,'_strand_nucleotide_order',lambda _: [('a',0,'FORWARD'),('b',0,'FORWARD')])
    job=SimpleNamespace(stages=[s.to_status() for s in specs],run_config={'torsion':{'protocol_draft':p}},status='completed',error=None)
    result=metrics.analyze(tmp_path,job,design)
    assert [r['step'] for r in result['rows']]==[0,500,1000,1500,2000]
    assert [r['command'] for r in result['rows']]==[10,10,10,0,-10]
    assert result['protocol']==p
    assert [s['start_step'] for s in result['protocol_stages']]==[0,1000]
    assert result['fixture']['target'] is None
    assert result['fixture']['target_range']==[-10,10]
    assert result['fixture']['largest_site_force_pn']>0
    assert result['late_reaction_to_applied'] is None
    assert 'changing command' in result['transfer_ratio_note']
    assert result['rows'][-1]['applied_torque_pn_nm']==pytest.approx(-10)


def test_schedule_owns_request_budget_and_clips_frame_interval_for_short_runs():
    from backend.api.routes_oxdna import RunRequest
    p=protocol('torque',[dict(kind='hold',value=10,steps=1000)])
    body=RunRequest(steps=6000000,steps_per_frame=10000,torsion=TorsionTest(mode='tangential',target=0,protocol_draft=p))
    assert body.steps==1000 and body.steps_per_frame==1000
    assert RunRequest.model_validate(body.model_dump()).steps==1000
