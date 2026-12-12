"""Local attachment records new work without claiming past-history verification."""
from uuid import uuid4

import pytest

from backend.api.part_evaluation import evaluate
from backend.api.part_proof_commands import dependencies, execute_long
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history

pytestmark = [pytest.mark.headless, pytest.mark.slow]


@pytest.fixture(scope='module')
def attachment_source():
    from experiments.nanoparticle_multi_distal_review import source
    return source(2)


def operation(source, selections):
    return {'request': {'operation': 'append', 'kind': 'nanoparticle-attach-overhang',
                       'params': {'nanoparticle_id': 'gold', 'overhang_id': selections[0][0],
                                  'strand_id': selections[0][1]}, 'expected_revision': 7},
            'header': {'identity': str(uuid4()), 'timestamp': '2026-12-12T12:00:00+00:00',
                       'source_revision': 7, 'source_design_id': source.id,
                       'attachment_recording_version': 1}}


def test_live_attachment_preserves_prefix_and_new_native_process_without_replaying(attachment_source, monkeypatch):
    from backend.api import part_evaluation_append
    from backend.api import part_np_fitting_commands as fitting
    from backend.core.part_np_fitting_contract import contract_defaults
    source, selections = attachment_source
    original = source.model_dump_json()
    executed = []
    validated_sources = []
    validate_source = fitting._validate_source

    def validate(design, nanoparticle_id):
        validated_sources.append((design, nanoparticle_id))
        return validate_source(design, nanoparticle_id)

    def execute(kind, current, params):
        executed.append(kind)
        return execute_long(kind, current, params)

    with monkeypatch.context() as scoped:
        scoped.setattr(fitting, '_validate_source', validate)
        scoped.setattr(part_evaluation_append, 'assess_part_history',
                       lambda *_a, **_k: pytest.fail('Live attachment replayed history'))
        result = evaluate(source, operation(source, selections), executor=execute)
    assert result['status'] == 'ready', result
    assert executed == ['nanoparticle-attach-overhang']
    assert len(validated_sources) == 1
    assert result['source_assessment']['status'] == 'not_run'
    assert result['attachment_evaluation']['history_replayed'] is False
    candidate = Design.model_validate(result['candidate'])
    assert candidate.feature_log[:-1] == source.feature_log
    row = candidate.feature_log[-1]
    assert row.params['engine'] == contract_defaults()['engine']
    assert row.design_snapshot_gz_b64 and row.post_state_gz_b64
    assert source.model_dump_json() == original
    reopened = Design.model_validate_json(candidate.model_dump_json())
    proof = assess_part_history(reopened, execute=execute_long, dependencies=dependencies)
    assert proof['status'] == 'verified', proof


@pytest.mark.parametrize('changes', [
    {'attachment_recording_version': True}, {'attachment_recording_version': 2},
    {'source_revision': 6}, {'source_design_id': 'other'},
])
def test_live_attachment_requires_exact_host_capture_context(attachment_source, changes):
    source, selections = attachment_source
    request = operation(source, selections)
    request['header'].update(changes)
    result = evaluate(source, request,
        executor=lambda *_a, **_k: pytest.fail('Invalid capture reached native execution'))
    assert result['status'] != 'ready'
    assert result['issues'][0]['code'] == 'invalid_capture_context'


def test_live_attachment_header_cannot_route_a_different_edit(attachment_source):
    source, selections = attachment_source
    request = operation(source, selections)
    request['request'].update(kind='nanoparticle-connection-relax', params={'nanoparticle_id': 'gold'})
    result = evaluate(source, request,
        executor=lambda *_a, **_k: pytest.fail('Different operation reached native execution'))
    assert result['status'] != 'ready'
    assert result['issues'][0]['code'] == 'invalid_capture_context'
