"""Numerical features support cold navigation and independent suppression."""
import pytest
from fastapi import HTTPException
from backend.api.crud import _seek_feature_log
from backend.api.part_history_suppression import prepare_suppression
from backend.api.part_navigation_worker import needs_worker
from backend.api.part_proof_commands import dependencies, execute_long
from backend.api.part_evaluation_worker import native_thread_limit
from backend.core.models import Design
from tests.test_part_history_navigation import strip_recovery

pytestmark = [pytest.mark.headless, pytest.mark.slow]


@pytest.fixture
def fitted():
    from experiments.nanoparticle_multi_distal_review import source
    from experiments.nanoparticle_distal_review import append_fit
    with native_thread_limit():
        base, selections = source(2)
        target, handle = selections[0]
        result = append_fit(base, 'nanoparticle-attach-overhang', {
            'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': handle})
    return strip_recovery(result)


def test_numerical_seek_empty_before_fit_end_and_suppression(fitted):
    before = fitted.model_dump_json()
    index = len(fitted.feature_log) - 1
    empty = _seek_feature_log(fitted, -2)
    assert not empty.nanoparticles
    preceding = _seek_feature_log(empty, index - 1)
    assert not preceding.nanoparticle_connection_versions
    end = _seek_feature_log(preceding, -1)
    assert end.nanoparticles == fitted.nanoparticles
    assert end.nanoparticle_connection_versions == fitted.nanoparticle_connection_versions
    assert end.feature_log == fitted.feature_log
    # Suppress directly while displaying an earlier stage, and return to end.
    with native_thread_limit():
        suppressed, _ = prepare_suppression(preceding, index, True,
            executor=execute_long, dependency_resolver=dependencies)
    reopened = Design.model_validate_json(suppressed.model_dump_json())
    assert reopened.feature_log[index].suppressed
    assert not reopened.nanoparticle_connection_versions
    assert not needs_worker(reopened, reopened.feature_log)
    assert not _seek_feature_log(_seek_feature_log(reopened, -2), -1).nanoparticle_connection_versions
    with native_thread_limit():
        restored, _ = prepare_suppression(reopened, index, False,
            executor=execute_long, dependency_resolver=dependencies)
    assert restored.nanoparticles == fitted.nanoparticles
    assert restored.nanoparticle_connection_versions == fitted.nanoparticle_connection_versions
    assert fitted.model_dump_json() == before


def test_bad_later_engine_does_not_block_earlier_stages(fitted):
    fitted.feature_log[-1].params['engine']['implementation_sha256'] = '0' * 64
    index = len(fitted.feature_log) - 1
    assert _seek_feature_log(fitted, index - 1).feature_log_cursor == index - 1
    with pytest.raises(HTTPException) as caught:
        _seek_feature_log(fitted, -1)
    assert caught.value.detail['code'] == 'engine_mismatch'
    assert caught.value.detail['feature_id'] == fitted.feature_log[-1].id
