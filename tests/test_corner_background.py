"""Async Corner completion: content ownership, persistence and actual worker output."""

import time

import pytest
from backend.api import corner_background as jobs
from backend.library import corner_runtime_store as cache
from backend.core.part_history_contract import create_empty_part


def test_cache_key_tracks_geometry_but_not_names_or_history():
    design = create_empty_part("original", "SQUARE")
    key = cache.key_for(design)
    renamed = design.model_copy(
        update={"metadata": design.metadata.model_copy(update={"name": "renamed"})}
    )
    assert cache.key_for(renamed) == key
    from backend.core.models import LatticeType

    assert (
        cache.key_for(design.model_copy(update={"lattice_type": LatticeType.HONEYCOMB}))
        != key
    )


def test_provider_identity_matches_relative_app_dir_and_spawned_import():
    import json
    from pathlib import Path
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    code = """
import json
from backend.api.display_result_cache import provider_version
from backend.library.corner_runtime_store import runtime_version, key_for
from backend.core.part_history_contract import create_empty_part
print(json.dumps([provider_version(), runtime_version(),
                  key_for(create_empty_part('provider-key', 'SQUARE'))]))
"""
    canonical = subprocess.check_output([sys.executable, '-c', code], cwd=root, text=True)
    relative = subprocess.check_output(
        [sys.executable, '-c', 'import sys; sys.path.insert(0, "..");' + code],
        cwd=root / 'frontend', text=True)
    assert json.loads(relative) == json.loads(canonical)


def test_persisted_result_and_pending_export(monkeypatch):
    design = create_empty_part("cache", "SQUARE")
    monkeypatch.setattr(jobs, "applies", lambda _: True)
    monkeypatch.setattr(jobs, "ensure", lambda *_, **kw: None)
    assert jobs.require_validated(design)["status"] == "not_checked"
    key = cache.key_for(design)
    cache.save(key, {"status": "validated", "geometry": {"nucleotides": [1]}})
    jobs.require_validated(design)
    assert cache.load(key)["geometry"]["nucleotides"] == [1]
    assert jobs.inspect(design)["corner_background"] is None  # no applicable worker


def test_new_cached_design_cancels_obsolete_job(monkeypatch):
    from backend.api.doc_context import get_current_doc

    design = create_empty_part("cached", "SQUARE")
    monkeypatch.setattr(jobs, "applies", lambda _: True)
    old = jobs.Job("obsolete", design)
    jobs._jobs[get_current_doc()] = old
    cache.save(cache.key_for(design), {"status": "validated"})
    jobs.ensure(design)
    assert old.cancelled.is_set()
    assert not jobs._jobs


@pytest.mark.slow
def test_real_worker_validates_lookup_and_reuses_identical_model(monkeypatch):
    from scripts.benchmark_corner_lookup import build_source
    from backend.api.corner_background_worker import CornerBackgroundWorker
    from backend.core.atomistic import build_atomistic_model
    from experiments.corner_lookup import lookup_screen

    # Real native authoring; no file publication or fabricated feature rows.
    with monkeypatch.context() as patch:
        patch.setattr(jobs, "ensure", lambda *a, **kw: "fixture")
        design = build_source(2, 3, 80)
    key = cache.key_for(design)
    before = design.model_dump()
    worker = CornerBackgroundWorker(design, key)
    started = time.monotonic()
    try:
        worker.start()
        while not worker.wait(0.1):
            assert time.monotonic() - started < 120
        assert worker.result()["status"] == "verified"
    finally:
        worker.close()
    result = cache.load(key)
    assert result["status"] == "validated", result
    assert result["provenance"]["method"] == "compact-library", result['provenance']
    assert result['validation_scope'] == 'seams-and-whole-v1'
    records = result["geometry"]["nucleotides"]
    assert any(record.get("corner_inserts") for record in records)
    assert all(
        record["placement_source"] == "corner-seam-o5-v1"
        for record in records
        if record.get("corner_inserts")
    )
    assert design.model_dump() == before
    model = build_atomistic_model(design)
    assert lookup_screen(design, model)["passed"]
    assert model == cache.validated_model(design)
    from backend.core.models import Design

    reopened = Design.model_validate_json(design.model_dump_json())
    assert cache.key_for(reopened) == key
    from backend.core.atomistic_cache import build_atomistic_model_cached

    assert build_atomistic_model_cached(reopened, fast_bridges=True) == model
    assert build_atomistic_model(reopened, include_proteins=True) == model
    print("Corner worker seconds:", time.monotonic() - started)


def test_unwritable_cache_does_not_fail_committed_display(monkeypatch, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")
    monkeypatch.setenv("NADOC_DISPLAY_CACHE_DIR", str(blocker))
    assert cache.load("missing") is None


def test_failed_worker_cleanup_releases_queue_and_preserves_preview(monkeypatch):
    from backend.api import doc_context

    design = create_empty_part("cleanup", "SQUARE")
    monkeypatch.setattr(jobs, "applies", lambda _: True)
    cache.save(
        cache.key_for(design),
        {"status": "checking", "geometry": {"nucleotides": ["preview"]}},
    )
    closed = []

    class BrokenWorker:
        def __init__(self, *args):
            pass

        def start(self):
            raise RuntimeError("worker failed")

        def close(self):
            closed.append(True)

    monkeypatch.setattr(
        "backend.api.corner_background_worker.CornerBackgroundWorker", BrokenWorker
    )
    jobs.ensure(design)
    deadline = time.monotonic() + 2
    while jobs._thread is not None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert closed == [True]
    assert not jobs._jobs
    value = cache.load(cache.key_for(design))
    assert value["status"] == "issues"
    assert value['retryable'] is True
    assert jobs.summary(cache.key_for(design), value)['retryable'] is True
    assert value["geometry"]["nucleotides"] == ["preview"]
    assert doc_context.get_current_doc() not in jobs._jobs


@pytest.mark.parametrize("geometry", [None, {"nucleotides": [1]}])
def test_search_status_accepts_missing_provisional_geometry(monkeypatch, geometry):
    design = create_empty_part("pending", "SQUARE")
    key = cache.key_for(design)
    monkeypatch.setattr(jobs, "ensure", lambda *a, **kw: key)
    cache.save(key, {"status": "refining", "geometry": geometry})
    packet = jobs.inspect(design)
    assert packet["corner_background"]["status"] == "refining"
    if geometry is None:
        assert "nucleotides" not in packet
    else:
        assert packet["nucleotides"] == [1]


@pytest.mark.parametrize("status", ["queued", "issues", "refining", "complete", "validated"])
def test_geometry_review_never_blocks_or_launches_checks(monkeypatch, status):
    design = create_empty_part("job-review", "SQUARE")
    monkeypatch.setattr(jobs, "applies", lambda _: True)
    def forbidden(*args, **kwargs):
        pytest.fail("A job advisory started a required review")
    monkeypatch.setattr(jobs, "ensure", forbidden)
    key = cache.key_for(design)
    value = {"status": status, "detail": "Original findings", "validation_scope": "diagnostic"}
    cache.save(key, value)
    result = jobs.geometry_review_advisory(design)
    assert result["advisory"] and result["status"] == status
    assert result["detail"] == "Original findings"
    assert cache.load(key) == value


def test_unavailable_review_does_not_block_diagnostic_job(monkeypatch):
    monkeypatch.setattr(jobs, "applies", lambda _: True)
    monkeypatch.setattr(jobs, "key_for", lambda _: (_ for _ in ()).throw(ValueError("review unavailable")))
    assert jobs.geometry_review_advisory(object())["status"] == "unavailable"
