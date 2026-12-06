import asyncio
from types import SimpleNamespace
from unittest.mock import Mock
from backend.core.remote_frame_health import analyze_refreshed_frame
from backend.core import md_health


def test_refreshed_frame_health_is_advisory_and_uses_canonical_analysis(tmp_path, monkeypatch):
    result = md_health.HealthCheckResult(passed=True, c1_paired_fraction=1, wc_ref_relative_fraction=1)
    compute = Mock(return_value=result)
    monkeypatch.setattr(md_health, 'run_health_check', compute)
    job = SimpleNamespace(package_dir=lambda _: tmp_path, name_stem='dna', live_frame=None)
    blob = asyncio.run(analyze_refreshed_frame(job, tmp_path, {'segment':'min', 'step':2000}))
    compute.assert_called_once_with(tmp_path, 'min', 'dna', safe_back=0, per_frame=False)
    assert blob['ready'] and blob['source'] == 'downloaded_cluster_frame'
    assert blob['frame_step'] == 2000 and blob['health']['blocking'] is False
    assert 'wc_per_frame' not in blob['health']
    assert (tmp_path / 'output/health.jsonl').is_file()
