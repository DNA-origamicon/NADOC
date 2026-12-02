"""A numerical prefix reverts through a private bounded job and one undo step."""
import time
import pytest
from backend.api import state, part_evaluation_jobs as jobs
from backend.api.crud import revert_to_before_feature
from backend.api.doc_context import set_current_doc, reset_current_doc
from backend.api.part_evaluation import EvaluationRequest, evaluate
from backend.api.part_history_revert import needs_job
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit
from experiments.recorded_review_process import Process

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_numerical_revert_job_keeps_fits_and_publishes_one_undo():
    token = set_current_doc('numerical-revert-test')
    identity = None
    try:
        base, selections = source(2)
        target, handle = selections[0]
        fitted = append_fit(base, 'nanoparticle-attach-overhang', {
            'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': handle})
        p = Process('Numerical revert test'); p.design = fitted
        p.append('nanoparticle-create', {'_proof_version': 1, 'nanoparticle_version': 1,
            'nanoparticle_id': 'remove-me', 'diameter_nm': 10.0}, 'Add second NP')
        original = p.design
        state.load_design(original)
        depth = state.undo_depth()
        index = len(original.feature_log) - 1
        assert needs_job(original, index)
        assert not needs_job(original, index - 1)
        receipt = revert_to_before_feature(index)
        identity = receipt['job_id']
        assert state.get_or_404() == original
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            status = jobs.inspect(identity)
            if status['status'] != 'running':
                break
            time.sleep(.05)
        assert status['result']['status'] == 'ready', status
        assert state.get_or_404() == original
        jobs.commit(identity)
        restored = state.get_or_404()
        assert restored.nanoparticles == fitted.nanoparticles
        assert restored.nanoparticle_connection_versions == fitted.nanoparticle_connection_versions
        assert len(restored.feature_log) == index
        assert state.undo_depth() == depth + 1
        state.undo()
        assert state.get_or_404() == original
        state.redo()
        assert state.get_or_404() == restored
        # Bad saved pins remain attributed errors, not a worker crash.
        broken = original.model_copy(deep=True)
        broken.feature_log[-2].params['engine']['implementation_sha256'] = '0'*64
        failed = evaluate(broken, {'request': {'operation':'revert','index':index,'expected_revision':0}, 'header':{}})
        assert failed['issues'][0]['code'] == 'engine_mismatch'
        assert failed['issues'][0]['feature_id'] == broken.feature_log[-2].id
    finally:
        if identity:
            jobs.inspect(identity, cancel=True)
            with jobs._lock:
                jobs._jobs.pop(identity, None)
        state.close_session()
        reset_current_doc(token)


@pytest.mark.parametrize('extra', [{'params': {}}, {'cascade': True}, {'expected_revision': None}])
def test_revert_request_rejects_unrelated_or_unguarded_inputs(extra):
    with pytest.raises(ValueError):
        EvaluationRequest.model_validate({'operation':'revert','index':0,'expected_revision':1, **extra})
