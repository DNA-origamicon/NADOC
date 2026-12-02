"""The independent publication worker fails closed on deadline or bad output."""
import subprocess
from types import SimpleNamespace
import pytest
from backend.core.models import Design
from experiments.recorded_review_process import ProcessRequired
from scripts import agent_structure_guard_worker as worker

pytestmark = pytest.mark.headless


def test_audit_timeout_is_a_publication_refusal(monkeypatch):
    def timeout(*args, **kwargs):
        assert kwargs['timeout'] == 180
        raise subprocess.TimeoutExpired(args[0], 180)
    monkeypatch.setattr(worker.subprocess, 'run', timeout)
    with pytest.raises(ProcessRequired, match='180 second allowance'):
        worker.bounded_audit(Design())


@pytest.mark.parametrize("output", ["not a receipt", '{"status":"failed"}', '[]'])
def test_broken_worker_output_cannot_be_a_verification_receipt(monkeypatch, output):
    monkeypatch.setattr(worker.subprocess, 'run', lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=output, stderr='worker exited'))
    with pytest.raises(ProcessRequired):
        worker.bounded_audit(Design())


def test_long_numerical_history_keeps_a_bounded_fail_closed_audit(monkeypatch):
    from backend.core.models import SnapshotLogEntry
    design = Design(feature_log=[SnapshotLogEntry(
        label=f'Attach {i}', op_kind='nanoparticle-attach-overhang', params={})
        for i in range(24)])
    assert worker.audit_seconds(design) == 1620
    def timeout(*args, **kwargs):
        assert kwargs['timeout'] == 1620
        raise subprocess.TimeoutExpired(args[0], 1620)
    monkeypatch.setattr(worker.subprocess, 'run', timeout)
    with pytest.raises(ProcessRequired, match='1620 second allowance'):
        worker.bounded_audit(design)
    assert worker.audit_seconds(design.copy_with(feature_log=design.feature_log * 4)) == 1800
