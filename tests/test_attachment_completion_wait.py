"""Completion observations preserve the existing job owner and publication gate."""

from collections import OrderedDict
from concurrent.futures import Future
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.api import part_evaluation_jobs as jobs


@pytest.fixture
def attachment(monkeypatch):
    admission = object()
    job = jobs.EvaluationJob("doc", lambda: None, 7, created=monotonic(),
        admitted_operation="append", admitted_kind="nanoparticle-attach-overhang",
        session_identity="session", admission=admission)
    monkeypatch.setattr(jobs, "_jobs", OrderedDict([("job", job)]))
    monkeypatch.setattr(jobs, "get_current_doc", lambda: "doc")
    monkeypatch.setattr(jobs, "_admission_context", lambda item: admission if item.admission is admission else None)
    monkeypatch.setattr(jobs.state, "verification_source_matches", lambda *args, **kwargs: True)
    return job


def waiter(job):
    entered, wake = Event(), Event()

    class ObservedEvent:
        def wait(self, timeout):
            assert jobs._lock.acquire(blocking=False), "waiting must release the jobs lock"
            jobs._lock.release()
            entered.set()
            return wake.wait(timeout)

        def set(self):
            wake.set()

        def is_set(self):
            return wake.is_set()

    job.completion = ObservedEvent()
    result = Future()

    def run():
        try:
            result.set_result(jobs.wait_attachment("job"))
        except BaseException as error:
            result.set_exception(error)

    thread = Thread(target=run)
    thread.start()
    assert entered.wait(1)
    return result, thread


def test_wait_wakes_after_result_and_cleanup_are_complete(attachment, monkeypatch):
    job = attachment
    result, thread = waiter(job)
    closed = Event()

    def supervise(*args, **kwargs):
        assert not job.completion.is_set()
        closed.set()
        return {"status": "ready", "issues": [], "candidate": {"private": True}}

    monkeypatch.setattr(jobs, "supervise", supervise)
    monkeypatch.setattr(jobs, "_request_matches", lambda *args: True)
    jobs._run(job, SimpleNamespace(id="part"), {})
    observed = result.result(timeout=1)
    thread.join(timeout=1)
    assert closed.is_set() and not thread.is_alive()
    assert observed["status"] == "complete"
    assert observed["result"] == {"status": "ready", "issues": []}
    assert job.result["candidate"] == {"private": True}


def test_timeout_is_only_a_running_observation(attachment):
    before = jobs.inspect("job")
    assert jobs.wait_attachment("job", wait_ms=1) == before
    assert attachment.status == "running" and attachment.result is None
    assert not attachment.cancelled.is_set() and not attachment.completion.is_set()


def test_cancel_wakes_without_claiming_cleanup_completed(attachment):
    result, thread = waiter(attachment)
    jobs.inspect("job", cancel=True)
    with pytest.raises(HTTPException) as error:
        result.result(timeout=1)
    thread.join(timeout=1)
    assert error.value.status_code == 409 and not thread.is_alive()
    assert attachment.status == "running"
    assert attachment.result is None


def test_eviction_wakes_without_returning_an_orphaned_result(attachment):
    result, thread = waiter(attachment)
    with jobs._lock:
        jobs._jobs.pop("job")
        jobs._discard_candidate(attachment)
    with pytest.raises(HTTPException) as error:
        result.result(timeout=1)
    thread.join(timeout=1)
    assert error.value.status_code == 404 and not thread.is_alive()


def test_source_change_is_still_rejected_after_wait(attachment, monkeypatch):
    result, thread = waiter(attachment)
    monkeypatch.setattr(jobs.state, "verification_source_matches", lambda *args, **kwargs: False)
    attachment.result = {"status": "ready", "issues": [], "candidate": {"private": True}}
    attachment.status = "complete"
    attachment.completion.set()
    observed = result.result(timeout=1)
    thread.join(timeout=1)
    assert not thread.is_alive()
    assert observed["stale"] and observed["result"]["status"] == "unverified"
    assert observed["result"]["issues"] == [{"code": "source_changed"}]
    assert attachment.result["status"] == "ready"  # observation does not mutate the private result


def test_other_document_cannot_observe_completion(attachment, monkeypatch):
    monkeypatch.setattr(jobs, "get_current_doc", lambda: "other")
    with pytest.raises(HTTPException) as error:
        jobs.wait_attachment("job", wait_ms=1)
    assert error.value.status_code == 404


@pytest.mark.parametrize("field,value", [("admitted_kind", "linear-pattern"),
    ("admitted_operation", "verify"), ("admission", None), ("session_identity", None)])
def test_only_host_admitted_attachments_can_wait(attachment, field, value):
    setattr(attachment, field, value)
    with pytest.raises(HTTPException) as error:
        jobs.wait_attachment("job", wait_ms=1)
    assert error.value.status_code == 422


@pytest.mark.parametrize("wait_ms", [0, -1, 1001, True, None, 1.5])
def test_wait_duration_is_bounded(attachment, wait_ms):
    with pytest.raises(HTTPException) as error:
        jobs.wait_attachment("job", wait_ms=wait_ms)
    assert error.value.status_code == 422


def test_expiration_wakes_and_keeps_expired_result_unavailable(attachment):
    attachment.created = monotonic() - jobs.RESULT_TTL - 1
    with pytest.raises(HTTPException) as error:
        jobs.wait_attachment("job", wait_ms=1)
    assert error.value.status_code == 410
    assert attachment.cancelled.is_set() and attachment.completion.is_set()


def test_combined_request_does_not_publish_on_wait_timeout(attachment, monkeypatch):
    from backend.api.attachment_completion import complete_attachment
    monkeypatch.setattr(jobs, 'commit', lambda identity: pytest.fail('Running work cannot commit'))
    assert complete_attachment('job', wait_ms=1)['status'] == 'running'
    assert attachment.status == 'running' and attachment.result is None


def test_combined_request_rechecks_the_existing_commit_guard(attachment, monkeypatch):
    from backend.api.attachment_completion import complete_attachment
    attachment.status = 'complete'
    attachment.result = {'status': 'ready', 'issues': [], 'candidate': {'private': True}}
    def changed_before_commit(identity):
        assert identity == 'job'
        raise HTTPException(409, detail='Design changed before publication')
    monkeypatch.setattr(jobs, 'commit', changed_before_commit)
    with pytest.raises(HTTPException) as error:
        complete_attachment('job', wait_ms=1)
    assert error.value.status_code == 409


@pytest.mark.parametrize('fault', ['failed', 'source_changed', 'cancelled', 'not_attachment'])
def test_combined_request_never_publishes_invalid_work(attachment, monkeypatch, fault):
    from backend.api.attachment_completion import complete_attachment
    attachment.status = 'complete'
    attachment.result = {'status': 'ready', 'issues': [], 'candidate': {'private': True}}
    monkeypatch.setattr(jobs, 'commit', lambda identity: pytest.fail('Invalid work cannot commit'))
    if fault == 'failed':
        attachment.result['status'] = 'failed'
    elif fault == 'source_changed':
        monkeypatch.setattr(jobs.state, 'verification_source_matches', lambda *args, **kwargs: False)
    elif fault == 'cancelled':
        attachment.cancelled.set()
    else:
        attachment.admitted_kind = 'linear-pattern'
    if fault in {'cancelled', 'not_attachment'}:
        with pytest.raises(HTTPException):
            complete_attachment('job', wait_ms=1)
    else:
        assert complete_attachment('job', wait_ms=1)['result']['status'] != 'ready'
