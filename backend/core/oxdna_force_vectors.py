"""Reconstruct recorded actuator forces; transport vectors, never molecular state."""
import numpy as np
from scipy.spatial.transform import Rotation
from backend.core.constants import OXDNA_LENGTH_UNIT
from backend.core.oxdna_torsion import TORQUE_UNIT, _balanced_forces
from backend.physics.oxdna_interface import OXDNA_FORCE_PN, oxdna_backbone_site

FORCE_KEY = '__torque_force__'


def applied_forces(fixture, drive, step, command_value=None):
    axis, center = np.asarray(fixture.axis), np.asarray(fixture.center)
    reference = np.asarray(fixture.drive_positions)
    value = command_value
    if fixture.mode == 'rotation':
        angle = fixture.rate*step if value is None else np.deg2rad(value)
        if fixture.force_law == 'tangential':
            from backend.core.oxdna_tangential_drive import tangential_forces
            return tangential_forces(drive, reference, center, axis, angle,
                                     rotation=True, stiffness=fixture.drive_stiffness)
        return (Rotation.from_rotvec(axis*angle).apply(reference-center)+center-drive)*fixture.drive_stiffness
    value = fixture.target if value is None else value
    if fixture.force_law == 'tangential':
        from backend.core.oxdna_tangential_drive import tangential_forces
        return tangential_forces(drive, reference, center, axis, value/TORQUE_UNIT, maintain=fixture.redistribute)
    if fixture.redistribute:
        from backend.core.oxdna_balanced_torque import couple_forces
        return couple_forces(drive, axis, value/TORQUE_UNIT, fixture.box)
    return (np.asarray(fixture.drive_forces) if command_value is None else
            _balanced_forces(reference-center, axis, command_value))


def force_records(fixture, raw, displayed, step, protocol=None):
    if not fixture or '_setup' not in fixture:
        return {}
    from backend.core.oxdna_torsion import TorsionFixture
    from backend.core.oxdna_schedule import command
    setup = TorsionFixture(**fixture['_setup'])
    keys = [tuple(k) if tuple(k) in raw else (*k, 0) for k in fixture['_drive_keys']]
    if any(k not in raw or k not in displayed for k in keys):
        raise ValueError('Driven force sites are absent from the displayed frame')
    drive = np.asarray([raw[k]['backbone_position'] for k in keys])/OXDNA_LENGTH_UNIT-np.asarray(setup.drive_images)
    force = applied_forces(setup, drive, step, command(protocol, step) if protocol else None)*OXDNA_FORCE_PN
    records = {}
    def basis(v):
        a, c = np.asarray(v['a1']), np.asarray(v['a3'])
        return np.column_stack((a, np.cross(c,a),c))
    for i,(key,f) in enumerate(zip(keys,force)):
        before,after=raw[key],displayed[key]
        vector=basis(after)@np.linalg.solve(basis(before),f)
        records[(FORCE_KEY,i,0)]={'backbone_position':oxdna_backbone_site(after['backbone_position'],after['a1'],after['a3']),
                                 'a1':vector,'a3':np.zeros(3)}
    return records


def saved_frame_forces(job, design, conf_path, displayed, workspace):
    if conf_path is None or not (job.run_config or {}).get('torsion'):
        return []
    from backend.core.oxdna_display_axis import display_fixture
    from backend.physics.oxdna_interface import read_configuration_full
    from backend.core.oxdna_runner import load_stage_specs
    directory=job.job_dir(workspace)
    fixture=display_fixture(job,workspace)
    raw=read_configuration_full(conf_path,design,copies=True,include_extra_bases=True,include_extensions=True)
    with conf_path.open() as stream: step=float(stream.readline().split('=')[1])
    spec=next((s for s in load_stage_specs(directory) if s.name==conf_path.parent.name),None)
    if spec is None: step=0
    protocol=spec.protocol if spec else next((s.protocol for s in load_stage_specs(directory) if s.protocol),None)
    step += banked_steps(conf_path) if spec else 0
    values=force_records(fixture,raw,displayed,step,protocol)
    return [{'position_nm':v['backbone_position'].tolist(),'force_pn':v['a1'].tolist()} for v in values.values()]


def banked_steps(path):
    import re
    name = path.name.split('.')[1] if path.name.startswith('trajectory.r') else None
    input_path=path.parent/(f'input.{name}.txt' if name else 'input.txt')
    match=re.search(r'# nadoc_banked_steps = (\d+)',input_path.read_text()) if input_path.exists() else None
    return int(match[1]) if match else 0


def frame_steps(path, indices):
    from backend.core.oxdna_frame_index import trajectory_offsets
    offsets=trajectory_offsets(path);banked=banked_steps(path);result={}
    with path.open('rb') as stream:
        for i in indices:
            stream.seek(offsets[i]);result[i]=float(stream.readline().split(b'=')[1])+banked
    return result
