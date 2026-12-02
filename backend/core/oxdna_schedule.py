"""Compile editor protocols into auditable native MD stages.

Loads are piecewise linear; temperatures are piecewise constant, sampling both
ramp endpoints. Each stage starts a native process, retaining checkpoint velocities
but reinitializing thermostat state. This is an approximation, not continuous oxpy.
"""
from dataclasses import replace
import math

MAX_STAGES = 2048


def pieces(protocol):
    """Integer partitions preserve exact durations; never round away short tails."""
    p = protocol.model_dump() if hasattr(protocol, 'model_dump') else protocol
    interval = p.get('update_steps', 100_000)
    result, elapsed = [], 0
    for index, row in enumerate(p['segments']):
        steps = row['steps']
        count = 1
        if row['kind'] == 'sine':
            count = max(math.ceil(steps / interval), math.ceil(row['cycles'] * 32))
        elif row['kind'] == 'ramp' and p['channel'] == 'temperature':
            count = max(2, math.ceil(steps / interval))
        if count > steps:
            raise ValueError('Sine protocols require at least 32 simulation steps per cycle.')
        if len(result) + count > MAX_STAGES:
            raise ValueError(f'Protocol exceeds {MAX_STAGES} native stages; increase the update interval or reduce cycles.')
        for i in range(count):
            a, b = i * steps // count, (i + 1) * steps // count
            start, end = value(row, a / steps), value(row, b / steps)
            if p['channel'] == 'temperature':
                start = end = value(row, i / max(1, count - 1))
            if not all(math.isfinite(v) for v in (start, end, end-start)):
                raise ValueError('Protocol commands exceed finite numerical range.')
            result.append(dict(channel=p['channel'], segment=index, start_step=elapsed+a,
                               steps=b-a, start=start, end=end))
        elapsed += steps
    if elapsed > 10_000_000_000:
        raise ValueError('Protocol total must not exceed 10,000,000,000 steps.')
    return result


def value(row, fraction):
    if row['kind'] == 'hold':
        return row['value']
    if row['kind'] == 'ramp':
        return row['from'] + (row['to'] - row['from']) * fraction
    return row['offset'] + row['amplitude'] * math.sin(2 * math.pi * row['cycles'] * fraction)


def active(config):
    p = (config or {}).get('protocol_draft')
    return p if p and p.get('enabled', False) else None


def cadence(steps, requested):
    limit = min(requested or max(1, steps // 100), steps)
    return max(d for i in range(1, math.isqrt(steps)+1) if steps % i == 0
               for d in (i, steps//i) if d <= limit)


def stages(stage, protocol, *, thermal=None):
    result = []
    for i, piece in enumerate(pieces(protocol)):
        temperature = f"{piece['start']+273.15:.10g}K" if thermal else stage.temperature
        result.append(replace(stage, name=f"{i+1}_{'thermal' if thermal else 'loading'}",
            steps=piece['steps'], protocol=piece, temperature=temperature,
            refresh_vel=False, min_bp_retained=0, thermal_ramp=thermal,
            max_backbone_force=None, max_backbone_force_far=None,
            print_conf_interval_override=cadence(piece['steps'], stage.print_conf_interval_override),
            print_energy_every_override=cadence(piece['steps'], stage.print_energy_every_override)))
    return result


def configure_loading(child, specs):
    from backend.core.oxdna_protocol import assign_stage_seeds
    protocol = active((child.run_config or {}).get('torsion'))
    if protocol:
        specs = assign_stage_seeds(stages(specs[0], protocol), child.random_seed)
        child.stages = [s.to_status() for s in specs]
        child.run_config['steps'] = sum(s.steps for s in specs)
    return specs


def command(piece, local_step):
    return piece['start'] + (piece['end']-piece['start']) * local_step / piece['steps']


def validate_loading(config):
    if config.redistribute and config.mode != "tangential":
        raise ValueError("Maintain torque is available only for torque control, not prescribed rotation.")
    protocol = config.protocol_draft
    if protocol and protocol.enabled:
        expected = 'rotation' if config.mode == 'rotation' else 'torque'
        if protocol.channel != expected:
            raise ValueError('Protocol units must match the Torque control mode.')
    return config


def validate_stage_edits(specs, overrides):
    """Schedule and force ownership cannot be overwritten by generic stage edits."""
    for s in specs:
        if s.protocol:
            for key in ('steps', 'temperature', 'external_forces', 'refresh_vel', 'forces_file'):
                if key in overrides.get(s.name, {}) and overrides[s.name][key] != getattr(s, key):
                    raise ValueError('Edit protocol durations and targets in the protocol editor.')


def preserve_loading_physics(specs, old_specs):
    """Regeneration changes only schedule/fixture fields, not the user's dynamics."""
    lookup = {s.name: s for s in old_specs}
    result = []
    for spec in specs:
        previous = lookup.get(spec.name)
        if (previous is None or previous.protocol != spec.protocol) and any(s.protocol for s in [*specs, *old_specs]):
            previous = old_specs[0] if old_specs else None
        if previous:
            fields = dict(forces_file=spec.forces_file, forces_meta=spec.forces_meta,
                          external_forces=spec.external_forces, absolute_forces=spec.absolute_forces,
                          efield=spec.efield, seed=spec.seed)
            if spec.protocol or previous.protocol:
                fields.update(name=spec.name, steps=spec.steps, protocol=spec.protocol,
                              refresh_vel=spec.refresh_vel,
                              print_conf_interval_override=cadence(spec.steps, spec.print_conf_interval_override if previous.protocol != spec.protocol else previous.print_conf_interval_override),
                              print_energy_every_override=cadence(spec.steps, spec.print_energy_every_override if previous.protocol != spec.protocol else previous.print_energy_every_override))
            spec = replace(previous, **fields)
        result.append(spec)
    return result


def varies_between(specs, start, end):
    values = []
    for spec in specs:
        p = spec.protocol
        if p and p['start_step'] < end and p['start_step'] + p['steps'] > start:
            values.extend(command(p, t-p['start_step']) for t in
                          (max(start, p['start_step']), min(end, p['start_step']+p['steps'])))
    return bool(values) and not math.isclose(min(values), max(values), rel_tol=1e-9, abs_tol=1e-12)


def normalize_request(body):
    """An enabled schedule owns the run budget and always saves its final frame."""
    for config in (body.torsion, body.thermal_ramp):
        protocol = config.protocol_draft if config else None
        if protocol and protocol.enabled:
            body.steps = sum(row.steps for row in protocol.segments)
            body.steps_per_frame = min(body.steps_per_frame, body.steps)
    return body


def loading_summary(fixture, config):
    """Do not label an inactive single target as the protocol's executed load."""
    import numpy as np
    from backend.core.oxdna_torsion import _balanced_forces
    from backend.physics.oxdna_interface import OXDNA_FORCE_PN
    config = config.model_dump() if hasattr(config, 'model_dump') else config
    result = fixture.summary()
    protocol = active(config)
    if protocol:
        intervals = pieces(protocol)
        values = [v for p in intervals for v in (p['start'], p['end'])]
        result.update(target=None, target_source='protocol', target_range=[min(values), max(values)],
                      protocol_steps=sum(p['steps'] for p in intervals))
        if fixture.mode == 'tangential':
            if fixture.force_law == 'tangential':
                from backend.core.oxdna_force_vectors import applied_forces
                forces = applied_forces(fixture, np.asarray(fixture.drive_positions), 0, max(map(abs,values)))
            elif fixture.redistribute:
                from backend.core.oxdna_balanced_torque import couple_forces
                from backend.core.oxdna_torsion import TORQUE_UNIT
                forces = couple_forces(fixture.drive_positions, fixture.axis,
                                       max(map(abs, values))/TORQUE_UNIT, fixture.box)
            else:
                forces = _balanced_forces(np.asarray(fixture.drive_positions)-fixture.center,
                                          np.asarray(fixture.axis), max(map(abs, values)))
            result['largest_site_force_pn'] = float(np.linalg.norm(forces, axis=1).max()*OXDNA_FORCE_PN)
    return result
