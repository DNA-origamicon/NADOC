"""Full-coverage corona recipes remain replayable and fit through the native job path."""
from uuid import uuid4

import pytest

from backend.api import part_np_application_commands as application, part_np_fitting_commands as fitting
from backend.api.part_proof_commands import dependencies, execute_long
from backend.core.models import Design
from backend.core.nanoparticle import estimate_thiol_coverage
from backend.core.part_history_contract import assess_part_history
from tests.test_part_pending_np_connections import append, graft, native_prefix as native_prefix

pytestmark = [pytest.mark.slow, pytest.mark.headless]


def corona(source, diameter, count):
    source = append(source, 'assign-scaffold-sequence',
        {'_proof_version': 1, 'scaffold_name': 'M13mp18'}, 'scaffold-sequence')
    source = append(source, 'nanoparticle-conjugation-delete', {
        '_proof_version': 1, 'thiol_version': 1, 'history_seed': str(uuid4()),
        'nanoparticle_id': 'gold', 'replace_conjugation_ids': ['gold-graft'],
    }, 'remove-small-corona')
    source = append(source, 'nanoparticle-patch', {
        '_proof_version': 1, 'nanoparticle_version': 1, 'nanoparticle_id': 'gold',
        'diameter_nm': diameter,
    }, 'resize-large-gold')
    values = graft(history_seed=str(uuid4()))
    values.update(count=count, conjugation_id='large-graft', replace_conjugation_ids=[])
    return append(source, 'nanoparticle-conjugate', values, 'full-coverage')


@pytest.mark.parametrize('diameter', [20., 100.])
def test_full_coverage_admission_and_independent_replay(native_prefix, diameter):
    count = estimate_thiol_coverage(diameter, 'direct_thiol')['estimated_capacity']
    source = corona(native_prefix, diameter, count)
    reopened = Design.model_validate_json(source.model_dump_json())
    fitting._source(reopened, 'gold')
    assert len(reopened.nanoparticle_conjugations[0].surface_strands) == count
    assert assess_part_history(reopened, execute=execute_long, dependencies=dependencies)['status'] == 'verified'


def test_32_handle_fit_and_replay(native_prefix):
    source = corona(native_prefix, 20., 32)
    target = next(o for o in source.overhangs if not o.auxiliary_endpoint)
    params = fitting.prepare_command('nanoparticle-attach-overhang', source,
        {'nanoparticle_id': 'gold', 'overhang_id': target.id,
         'strand_id': source.nanoparticle_conjugations[0].surface_strands[0].strand_id},
        history_seed=str(uuid4()), created_at=1.)
    actual, diagnostics = fitting.evaluate('nanoparticle-attach-overhang', source, params)
    assert diagnostics['residual_nm'] < .02
    replayed = execute_long('nanoparticle-attach-overhang', Design.model_validate_json(source.model_dump_json()), params)
    assert replayed.nanoparticle_conjugations == actual.nanoparticle_conjugations
    assert replayed.nanoparticle_connection_versions == actual.nanoparticle_connection_versions
    assert len(actual.nanoparticle_conjugations[0].surface_strands) == 32


def test_excess_work_remains_bounded(native_prefix):
    from backend.core.part_command_errors import CommandContractError
    source = native_prefix.model_copy(deep=True)
    source.helices[0].length_bp = application.MAX_APPLICATION_BASES + 1
    with pytest.raises(CommandContractError, match='emitted-base allowance'):
        application._work_admission(source)


def test_100nm_full_coverage_fits_in_real_worker(native_prefix):
    from backend.api.part_evaluation import EvaluationRequest
    from backend.api.part_evaluation_capture import capture_for_evaluation
    from backend.api.part_evaluation_worker import EvaluationWorker
    source = corona(native_prefix, 100., 3142)
    target = next(o for o in source.overhangs if not o.auxiliary_endpoint)
    request = EvaluationRequest.model_validate({'operation': 'append', 'kind': 'nanoparticle-attach-overhang',
        'expected_revision': 7, 'params': {'nanoparticle_id': 'gold', 'overhang_id': target.id,
        'strand_id': source.nanoparticle_conjugations[0].surface_strands[0].strand_id}})
    captured = capture_for_evaluation(source, request=request, revision=7)
    worker = EvaluationWorker(captured, {'request': request.model_dump(mode='json'), 'header': {
        'identity': str(uuid4()), 'timestamp': '2026-11-21T12:00:00+00:00',
        'source_revision': 7, 'source_design_id': source.id}})
    try:
        worker.start()
        assert worker.wait(120), 'Full-coverage fitting worker timed out'
        result = worker.result()
        assert result['status'] == 'ready', result
        reopened = Design.model_validate_json(Design.model_validate(result['candidate']).model_dump_json())
        assert len(reopened.nanoparticle_conjugations[0].surface_strands) == 3142
        assert reopened.nanoparticle_connection_versions[0].residual_nm < .02
        assert assess_part_history(reopened, execute=execute_long, dependencies=dependencies)['status'] == 'verified'
    finally:
        worker.close()


def test_free_corona_geometry_retains_exact_helix_without_global_scans(native_prefix, monkeypatch):
    from backend.core import deformation
    source = native_prefix
    free = next(h for h in source.helices if h.id.startswith('__np__'))
    expected = (free if deformation._helix_preserves_stored_pose(free, source)
                else deformation._normalize_helix_for_grid(free, source.lattice_type))
    monkeypatch.setattr(deformation, '_helix_preserves_stored_pose',
                        lambda *_: pytest.fail('Free carrier scanned whole-document ownership'))
    assert deformation.effective_helix_for_geometry(free, source) is expected
