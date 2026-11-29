"""Exercise real native preview + isolated lookup advice without publishing files."""

import pytest

from backend.api import headless_build as hb, state
from backend.api.corner_preview import evaluate_corner_preview
from backend.api.corner_score_worker import evaluate
from backend.core.models import LatticeType


@pytest.mark.slow
def test_score_is_read_only_and_never_claims_geometry_validation():
    with hb.scratch_session(LatticeType.SQUARE):
        hb.create_bundle(
            [[0, 0], [0, 1], [1, 0], [1, 1]],
            168,
            lattice=LatticeType.SQUARE,
            separate_fresh_extrusions=False,
        )
        hb.add_cluster(
            "Score test", [h.id for h in state.get_or_404().helices], log=True
        )
        source, revision = state.copy_for_persist()
        cluster = next(c for c in source.cluster_transforms if c.name == "Score test")
        _, candidate = evaluate_corner_preview(
            source,
            dict(cluster_id=cluster.id, position_bp=84, angle_deg=90, direction_deg=0),
        )
        original = candidate.model_dump_json()
        result = evaluate(candidate, lambda: None)
        assert result["value"] is not None, result
        assert 0 <= result["value"] <= 100
        assert "exactly" in result["coverage"]
        assert result["geometry_pending"] is True
        assert "after Apply" in result["geometry"]
        assert candidate.model_dump_json() == original
        assert state.copy_for_persist()[1] == revision
        assert state.get_or_404().model_dump() == source.model_dump()


def test_cancelled_score_reaps_its_process(monkeypatch):
    from backend.api import corner_score_worker as module
    from backend.api.corner_preview_stream import PreviewCancelled

    closed = []

    class PendingWorker:
        def __init__(self, design):
            pass

        def start(self):
            pass

        def wait(self, timeout):
            return False

        def close(self):
            closed.append(True)

    monkeypatch.setattr(module, "CornerScoreWorker", PendingWorker)

    def cancelled():
        raise PreviewCancelled()

    with pytest.raises(PreviewCancelled):
        module.evaluate(None, cancelled)
    assert closed == [True]


def test_score_timeout_is_unavailable_and_reaps_process(monkeypatch):
    from backend.api import corner_score_worker as module

    closed = []

    class PendingWorker:
        def __init__(self, design):
            pass

        def start(self):
            pass

        def wait(self, timeout):
            return False

        def close(self):
            closed.append(True)

    ticks = iter([0, 31])
    monkeypatch.setattr(module, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(module, "CornerScoreWorker", PendingWorker)
    score = module.evaluate(None, lambda: None)
    assert score["value"] is None
    assert score["geometry_pending"]
    assert closed == [True]


@pytest.mark.slow
@pytest.mark.parametrize(
    "platform,angle,direction,position", [(False, 60, 0, 84), (True, 60, 30, 70)]
)
def test_reviewed_hc_sources_supply_exact_score(platform, angle, direction, position):
    from experiments.honeycomb_corner_sources import source

    design = source(angle, direction, position=position, platform=platform)
    original = design.model_dump_json()
    result = evaluate(design, lambda: None)
    assert result["value"] == 100, result
    assert "HC 6HB + platform" in result["coverage"]
    assert "not enabled" not in result["coverage"]
    assert result["geometry_pending"] is True
    assert design.model_dump_json() == original


def test_hc_score_refuses_missing_or_tampered_catalog(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from backend.library import corner_score_sources as sources

    monkeypatch.setattr(sources, "HC_TABLE", tmp_path)
    with pytest.raises(FileNotFoundError):
        sources.score_source(SimpleNamespace(lattice_type=LatticeType.HONEYCOMB))
