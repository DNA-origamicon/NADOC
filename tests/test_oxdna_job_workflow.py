from types import SimpleNamespace

import pytest

from backend.core.oxdna_job_workflow import settings_editable, submission_failed


def job(**changes):
    return SimpleNamespace(status="queued", execution_target="runpod", error=None,
                           slurm_job_id=None, runpod_pod_id=None, remote_state=None,
                           stages=[SimpleNamespace(status="pending", started_at=None,
                                                   completed_steps=0, resumed=False)], **changes)


def test_allocation_failure_preserves_prepared_editable_job():
    item = job()
    submission_failed(item, "no host available")
    assert item.status == "queued"
    assert "Retry Submit" in item.error
    assert settings_editable(item)


def test_legacy_capacity_failure_is_editable_but_preparation_failure_is_not():
    item = job()
    item.status, item.error = "failed", "RunPod execution failed: no host available"
    assert settings_editable(item)
    item.error = "Preparation failed: missing topology"
    assert not settings_editable(item)


@pytest.mark.parametrize("receipt", [{"allocation_received": True}, {"submission_uncertain": True}])
def test_receipt_freezes_settings_and_prevents_failed_execution_becoming_queued(receipt):
    item = job()
    item.remote_state = receipt
    submission_failed(item, "connection failed")
    assert item.status == "failed"
    assert not settings_editable(item)


def test_started_stage_is_not_editable_even_if_status_was_reset():
    item = job()
    item.stages[0].started_at = 1
    assert not settings_editable(item)


def test_api_creation_defaults_to_preparation_without_submission():
    from backend.api.routes_oxdna import CreateOxdnaJobRequest
    assert CreateOxdnaJobRequest().autostart is False
    # Explicit automation clients retain their intentional start request.
    assert CreateOxdnaJobRequest(autostart=True).autostart is True
