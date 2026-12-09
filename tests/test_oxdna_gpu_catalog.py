import pytest

from backend.core.oxdna_gpu_catalog import catalog, compute_arch


def test_live_catalog_is_not_limited_to_namd_shortlist():
    rows = {g.key: g for g in catalog({"Future GPU": {
        "display": "Future", "vram_gb": 42, "on_demand": 0.7}})}
    assert rows["Future GPU"].vram_mb == 42 * 1024
    assert rows["Future GPU"].sm == "auto"
    assert "NVIDIA H200" in rows


@pytest.mark.parametrize("reported,arch", [("8.9\n", "89"), ("12.0", "120"), ("9.0\n9.0\n", "90")])
def test_actual_compute_capability(reported, arch):
    assert compute_arch(reported) == arch


@pytest.mark.parametrize("reported", ["", "N/A", "8.9\n9.0", "8.9; id"])
def test_unusable_probe_is_an_explicit_failure(reported):
    with pytest.raises(ValueError):
        compute_arch(reported)


def test_cli_keeps_aliases_and_accepts_other_gpu_ids():
    from scripts.submit_runpod_oxdna import _target
    assert _target("h200").gpu_id == "NVIDIA H200"
    assert _target("NVIDIA GeForce RTX 4090").cuda_arch == "auto"


def test_smoke_evidence_is_device_specific_and_does_not_limit_catalog():
    from backend.core.oxdna_gpu_catalog import smoke_results
    rows = smoke_results()
    assert rows['NVIDIA GeForce RTX 4090']['cuda_arch'] == '89'
    assert all(row['status'] == 'passed' for row in rows.values())
    assert 'Future GPU' not in rows
    assert 'Future GPU' in {g.key for g in catalog({'Future GPU': {}})}


@pytest.mark.parametrize('contents', ['invalid json', '[]', '{"results":null}',
                                    '{"results":[{"gpu":"old", "status":"passed", "source_revision":"old"}]}'])
def test_missing_unreadable_or_old_evidence_means_untested(tmp_path, contents):
    from backend.core.oxdna_gpu_catalog import smoke_results
    path = tmp_path/'evidence.json'
    assert smoke_results(path) == {}
    path.write_text(contents)
    assert smoke_results(path) == {}
