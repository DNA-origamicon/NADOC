"""Carry the fixed simulation axis through the exact molecular display transform.

This transports a fixture, not a fit to the deformed beam. No molecular state changes.
"""
import numpy as np

AXIS_KEY = ('__torque_axis__', 0, 0)


def axis_in_display(fixture, raw, displayed, box):
    if not fixture:
        return None
    preferred = tuple(fixture.get('reference_key', ()))
    key = preferred if preferred in raw and preferred in displayed else next(
        (k for k in raw if k in displayed and not str(k[0]).startswith('__') and 'a3' in raw[k]), None)
    if key is None:
        return None
    before, after = raw[key], displayed[key]
    def basis(v):
        a, c = np.asarray(v['a1']), np.asarray(v['a3'])
        return np.column_stack((a, np.cross(c, a), c))
    rotation = basis(after) @ np.linalg.inv(basis(before))
    # Choose the reference particle's image once for the entire fixture frame.
    # Independently minimum-imaging the center breaks deliberately offset axes.
    reference = np.asarray(before['backbone_position']).copy()
    if box is not None and 'reference_position_nm' in fixture:
        box = np.asarray(box)
        reference -= box * np.round((reference - fixture['reference_position_nm']) / box)
    delta = np.asarray(fixture['center_nm']) - reference
    center = np.asarray(after['backbone_position']) + rotation @ delta
    direction = rotation @ np.asarray(fixture['axis'])
    return {'position_nm': center.tolist(), 'direction': direction.tolist()}


def axis_record(fixture, raw, displayed, box):
    value = axis_in_display(fixture, raw, displayed, box)
    return {AXIS_KEY: {'backbone_position': np.asarray(value['position_nm']),
                       'a1': np.asarray(value['direction']), 'a3': np.zeros(3)}} if value else {}


def display_fixture(job, workspace):
    """Use a clamped site as periodic image reference, avoiding mobile ssDNA turns."""
    import json
    from backend.core.models import Design
    from backend.core.constants import OXDNA_LENGTH_UNIT
    from backend.physics.oxdna_interface import _strand_nucleotide_order
    fixture = (job.run_config or {}).get('torsion_fixture')
    if not fixture:
        return None
    directory = job.job_dir(workspace)
    setup = json.loads((directory / 'torsion_setup.json').read_text())
    design = Design.from_json((directory / 'design.json').read_text())
    prefix = 'clamp' if setup['clamp_indices'] else 'drive'
    index = setup[f'{prefix}_indices'][0]
    return {**fixture, '_setup': setup, '_drive_keys': [list(_strand_nucleotide_order(design))[i] for i in setup['drive_indices']], 'reference_key': list(_strand_nucleotide_order(design))[index],
            'reference_position_nm': (np.asarray(setup[f'{prefix}_positions'][0]) * OXDNA_LENGTH_UNIT).tolist()}


def relaxed_axis(job, design, conf_path, displayed, workspace):
    from backend.physics.oxdna_interface import read_configuration_full, _parse_box_nm
    fixture = display_fixture(job, workspace)
    if not fixture or conf_path is None:
        return None
    raw = read_configuration_full(conf_path, design, copies=True, include_extra_bases=True, include_extensions=True)
    return axis_in_display(fixture, raw, displayed, _parse_box_nm(conf_path))


def checkpoint_display_frame(job, design, conf_path, displayed, workspace):
    """Canonical design coordinates → this visible frame, via the frozen job seed.

    The same registration as force preparation is inverted by editor gestures.
    It changes neither the recorded fixture nor any molecular coordinates.
    """
    from backend.core.constants import OXDNA_LENGTH_UNIT
    from backend.core.oxdna_torsion import checkpoint_registration, read_configuration
    from backend.physics.oxdna_interface import _strand_nucleotide_order, read_configuration_full, _parse_box_nm

    directory = job.job_dir(workspace)
    seed, reference = directory / 'conf.dat', directory / 'design_ref.dat'
    if not job.parent_job_id or conf_path is None or not seed.is_file() or not reference.is_file():
        return None
    order = list(_strand_nucleotide_order(design))
    with seed.open('rb') as stream:
        _, box, frame = read_configuration(stream, len(order))
    _, registration, source_center, gauge_center = checkpoint_registration(
        design, reference, order, frame[:, :3], box)
    fixture = display_fixture(job, workspace) or {}
    raw = read_configuration_full(conf_path, design, copies=True, include_extra_bases=True, include_extensions=True)
    # Transport three unit directions using exactly the same unwrap/alignment as the arrow.
    origin = gauge_center * OXDNA_LENGTH_UNIT
    reference_fixture = {**fixture, 'center_nm': origin}
    mapped = [axis_in_display({**reference_fixture, 'axis': axis}, raw, displayed,
                              _parse_box_nm(conf_path)) for axis in registration.as_matrix().T]
    if any(v is None for v in mapped):
        return None
    rotation = np.column_stack([v['direction'] for v in mapped])
    translation = np.asarray(mapped[0]['position_nm']) - rotation @ (source_center * OXDNA_LENGTH_UNIT)
    return {'rotation': rotation.tolist(), 'translation_nm': translation.tolist(),
            'reference': 'frozen_job_checkpoint'}


def displayed_helical_axes(design, geometry, reference_path, displayed):
    """Transport helix centerline points using the actual exported reference frames.

    Native Full backbone coordinates can be O5′ sites, not particle CMs. Reading
    design_ref.dat avoids treating those different positions or frames as equal.
    """
    from backend.physics.oxdna_interface import read_configuration_full
    reference = read_configuration_full(reference_path, design, copies=True)
    result = {}
    for nuc in geometry:
        point = (nuc.get('helical_site') or {}).get('axis_point')
        if point is None:
            continue
        key = (nuc['helix_id'], nuc['bp_index'], nuc['direction'], nuc.get('copy_k', 0))
        if key not in reference:
            key = key[:3]
        if key not in reference or key not in displayed:
            continue
        a, b = reference[key], displayed[key]
        def basis(v):
            a1, a3 = np.asarray(v['a1']), np.asarray(v['a3'])
            return np.column_stack((a1, np.cross(a3,a1), a3))
        rotation = basis(b) @ np.linalg.inv(basis(a))
        result[key] = (np.asarray(b['backbone_position']) + rotation @ (
            np.asarray(point) - a['backbone_position'])).tolist()
    return result
