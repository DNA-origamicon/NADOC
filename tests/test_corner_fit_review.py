"""Review protocol refusal checks; no candidate geometry is authored in unit tests."""
import pytest
from pydantic import ValidationError
from backend.api.corner_fit_review import ReviewCommand, replay_review
from backend.api.routes_corner import CornerPlacementReviewRequest, review_corner_placement
from fastapi import HTTPException


def test_unknown_review_profile_and_hidden_inputs_are_rejected():
    with pytest.raises(ValidationError):
        ReviewCommand(profile='skip-validation')
    with pytest.raises(ValidationError):
        ReviewCommand(atomistic_reference={})


def test_review_requires_actual_recorded_command():
    with pytest.raises(ValueError, match='AGENT_PROCESS_REQUIRED'):
        replay_review({'review_feature_log': []})


def test_lookup_review_rejects_changed_table_before_source_evaluation(monkeypatch):
    from types import SimpleNamespace
    import experiments.corner_lookup as module
    monkeypatch.setattr(module,'Lookup',lambda:SimpleNamespace(input_hashes={'table':'new'}))
    with pytest.raises(ValueError,match='lookup inputs changed'):
        replay_review({'review_feature_log':[{'command':{'profile':'exact-lookup-v1'},
                                              'lookup_inputs':{'table':'old'}}]})


def test_stale_review_does_not_run_worker(monkeypatch):
    from backend.api import state, corner_fit_review
    monkeypatch.setattr(state, 'copy_for_persist', lambda: (None, 1))
    def forbidden(*args):
        pytest.fail('A stale source must not start candidate evaluation')
    monkeypatch.setattr(corner_fit_review, 'record_review', forbidden)
    with pytest.raises(HTTPException) as error:
        review_corner_placement(CornerPlacementReviewRequest(expected_design_id='old', expected_revision=0))
    assert error.value.status_code == 409


def test_prepared_review_refuses_arbitrary_paths():
    from backend.api.corner_fit_review_files import prepared_review
    with pytest.raises(ValueError, match='Unknown prepared'):
        prepared_review('../../workspace/corner_test.nadoc')


def test_busy_review_does_not_spawn_another_worker(monkeypatch):
    from types import SimpleNamespace
    from backend.api import state, corner_fit_review, routes_corner
    monkeypatch.setattr(state, 'copy_for_persist', lambda: (SimpleNamespace(id='part'), 1))
    monkeypatch.setattr(corner_fit_review, 'record_review', lambda *args: pytest.fail('busy worker'))
    assert routes_corner._corner_review_slot.acquire(blocking=False)
    try:
        with pytest.raises(HTTPException) as error:
            review_corner_placement(CornerPlacementReviewRequest(expected_design_id='part', expected_revision=1))
        assert error.value.status_code == 409
    finally:
        routes_corner._corner_review_slot.release()


def test_review_slot_is_released_after_failure(monkeypatch):
    from types import SimpleNamespace
    from backend.api import state, corner_fit_review, routes_corner
    monkeypatch.setattr(state, 'copy_for_persist', lambda: (SimpleNamespace(id='part'), 1))
    def fail(*args):
        raise ValueError('invalid candidate')
    monkeypatch.setattr(corner_fit_review, 'record_review', fail)
    with pytest.raises(HTTPException) as error:
        review_corner_placement(CornerPlacementReviewRequest(expected_design_id='part', expected_revision=1))
    assert error.value.status_code == 422
    assert routes_corner._corner_review_slot.acquire(blocking=False)
    routes_corner._corner_review_slot.release()
