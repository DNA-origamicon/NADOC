"""Process-local source ownership and native equality for picker preparation."""

from uuid import uuid4

import pytest

from backend.api.part_evaluation import evaluate
from backend.core import nanoparticle_distal_placement as placement
from backend.core.nanoparticle_attachment_preparation import (
    prepare_attachment, prepared_geometry, use_attachment_preparation,
)
from backend.core.design_geometry import fitting_geometry
from backend.core.models import Design
from tests.plasmonic_input import PLASMONIC_PATH, read_plasmonic_input

pytestmark = [pytest.mark.headless, pytest.mark.slow]

_PATH = PLASMONIC_PATH


def _operation(source, particle, target):
    return {
        'request': {'operation': 'append', 'kind': 'nanoparticle-attach-overhang',
                    'params': {'nanoparticle_id': particle, 'overhang_id': target},
                    'expected_revision': 7},
        'header': {'identity': str(uuid4()), 'timestamp': '2026-12-12T12:00:00+00:00',
                   'source_revision': 7, 'source_design_id': source.id,
                   'attachment_recording_version': 1},
    }


def test_preparation_requires_the_exact_capture_and_particle_and_restores_scope():
    source = Design.model_validate_json(read_plasmonic_input(_PATH))
    particle = 'b888ceb6-a433-40fd-b176-0338f6968d2c'
    prepared = prepare_attachment(source, particle)
    assert prepared_geometry(source, particle) is None
    with use_attachment_preparation(prepared, source, particle):
        assert prepared_geometry(source, particle)[1] is prepared.records
        assert prepared_geometry(source, 'other') is None
        with use_attachment_preparation(prepared, source.model_copy(), particle):
            assert prepared_geometry(source, particle) is None
        assert prepared_geometry(source, particle)[0] is prepared
        changed = source.copy_with(metadata=source.metadata.model_copy(update={'name': 'Other'}))
        assert prepared_geometry(changed, particle) is None
    assert prepared_geometry(source, particle) is None
    with pytest.raises(ValueError, match='existing nanoparticle'):
        prepare_attachment(source, 'missing')


@pytest.mark.parametrize(('particle', 'target'), [
    ('04e5b741-253d-5c0b-aaad-285bdb8e9445', 'ovhg_h_XY_2_3_71_3p'),
    ('b888ceb6-a433-40fd-b176-0338f6968d2c', 'ovhg_h_XY_2_3_7_3p'),
])
def test_prepared_plasmonic_native_command_has_identical_records_and_exclusions(monkeypatch, particle, target):
    from backend.api import nanoparticle_attachment
    from backend.core import atomistic
    from tests.test_overhang_root_emission import assert_native_endpoint_emission
    raw = read_plasmonic_input(_PATH)
    source = Design.model_validate_json(raw)
    original = source.model_dump_json()
    prepared = prepare_attachment(source, particle)
    problem = placement._problem
    checked = []
    native = atomistic.build_atomistic_model
    root_scopes = []

    def observed_atoms(design, **kwargs):
        if kwargs.get('_emit_nucleotide_keys') is not None:
            root_scopes.append(kwargs['_emit_nucleotide_keys'])
        return assert_native_endpoint_emission(native, design, kwargs)

    def observed(design, nanoparticle_id, pending):
        result = problem(design, nanoparticle_id, pending)
        initial, anchors, actual, _ = result
        assert actual.geometry == fitting_geometry(design)
        # Independently rebuild the complete obstacle set with the cache off.
        with use_attachment_preparation(None, source, particle):
            fresh = problem(design, nanoparticle_id, pending)[2]
        for delta in ([0., 0., 0.], [.1, -.2, .3], [-1., .3, .5]):
            pose = initial.copy()
            pose[:3, 3] += delta
            assert actual(pose) == pytest.approx(fresh(pose), abs=1e-12)
        assert len(anchors) == len(actual.rows)
        checked.append(len(anchors))
        return result

    monkeypatch.setattr(placement, '_problem', observed)
    monkeypatch.setattr(atomistic, 'build_atomistic_model', observed_atoms)
    monkeypatch.setattr(nanoparticle_attachment, 'particle_clearance',
                       lambda *_a, **_k: pytest.fail('Caller repeated the exact emitted core-clearance query'))
    with use_attachment_preparation(prepared, source, particle):
        result = evaluate(source, _operation(source, particle, target))
    assert result['status'] == 'ready', result
    candidate = Design.model_validate(result['candidate'])
    assert candidate.feature_log[:-1] == source.feature_log
    assert candidate.feature_log[-1].params['overhang_id'] == target
    assert checked and max(checked) == (1 if particle.startswith('04e') else 2)
    assert root_scopes and all(len(keys) == 2 for keys in root_scopes)
    assert source.model_dump_json() == original
    assert _PATH.read_bytes() == raw
