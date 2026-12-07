"""Operational regressions: failures must propagate, interruption stays resumable."""

import importlib.util
import json
import signal
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest

spec = importlib.util.spec_from_file_location(
    "continuity_runner", Path(__file__).parents[1] / "scripts/run_corner_continuity.py"
)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


@pytest.mark.parametrize("behavior,expected", [("failure", 1), ("interrupt", 130)])
def test_case_failure_or_interruption_never_seals(
    tmp_path, monkeypatch, behavior, expected
):
    (tmp_path / "code").mkdir()
    task = {
        "name": "refit-0",
        "mode": "refit",
        "target": {"id": "a"},
        "donors": [{"id": "b"}],
    }
    (tmp_path / "manifest.json").write_text(
        json.dumps(dict(code={}, source_hashes={}, plan=[task]))
    )

    class Cancelled(Exception):
        pass

    def child(*args):
        if behavior == "interrupt":
            signal.raise_signal(signal.SIGINT)
            raise Cancelled()
        return 17, 0.1

    monkeypatch.setitem(
        sys.modules,
        "run_corner_campaign_parallel",
        SimpleNamespace(
            run_child=child, child_environment=lambda *a: {}, Cancelled=Cancelled
        ),
    )
    assert runner.run(SimpleNamespace(root=tmp_path, workers=1, limit=None)) == expected
    assert not (tmp_path / "cases/refit-0/complete.json").exists()
    state = json.loads((tmp_path / "cases/refit-0/state.json").read_text())
    assert state["status"] == ("error" if behavior == "failure" else "interrupted")


def test_resume_refuses_changed_source(tmp_path, monkeypatch):
    (tmp_path / "code").mkdir()
    folder = tmp_path / "cases/refit-0"
    folder.mkdir(parents=True)
    source = tmp_path / "source"
    source.write_text("old")
    h = runner.sha(source)
    report = folder / "report.json"
    report.write_text(json.dumps({"source_hashes": {str(source): h}}))
    (folder / "complete.json").write_text(
        json.dumps({"files": {"report.json": runner.sha(report)}})
    )
    source.write_text("changed")
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            dict(code={}, source_hashes={}, plan=[{"name": "refit-0", "mode": "refit"}])
        )
    )
    monkeypatch.setitem(
        sys.modules,
        "run_corner_campaign_parallel",
        SimpleNamespace(run_child=None, child_environment=None, Cancelled=RuntimeError),
    )
    with pytest.raises(AssertionError):
        runner.run(SimpleNamespace(root=tmp_path, workers=1, limit=None))
