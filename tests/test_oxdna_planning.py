"""oxDNA previews must never size explicit solvent or use NAMD memory models."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from backend.api import oxdna_vram_preview, oxdna_planning, routes_cluster, routes_md_runtime, routes_runpod
from backend.core import cluster_config, runpod_preflight
from backend.core.oxdna_resources import cluster_defaults


def forbidden(*args, **kwargs):
    raise AssertionError("oxDNA reached an atomistic estimator")


def test_slurm_dispatch_uses_frozen_topology_without_atomistic_estimator(monkeypatch):
    monkeypatch.setattr(oxdna_vram_preview, "preview", lambda _: {"available": False})
    monkeypatch.setattr(routes_md_runtime, "resolve_size", forbidden)
    monkeypatch.setattr(oxdna_planning, "system_size", lambda jid: {"n_particles": 22378, "size_source": jid})
    req = routes_cluster.SlurmPreviewRequest(engine="oxdna", oxdna_job_id="frozen")
    result = asyncio.run(routes_cluster.cluster_slurm_preview(req))
    assert result["n_particles"] == 22378
    assert result["size_source"] == "frozen"
    assert "n_atoms" not in result
    assert "memory" not in result["resources"]
    assert result["resources"]["mem_gb"] == 16
    assert "not measured requirements" in result["resources"]["notes"][0]


def test_namd_remains_default(monkeypatch):
    called = AsyncMock(return_value=(None, None, None))
    monkeypatch.setattr(routes_md_runtime, "resolve_size", called)
    assert routes_runpod.JobPreviewRequest().engine == "namd"
    asyncio.run(routes_cluster.cluster_slurm_preview(routes_cluster.SlurmPreviewRequest()))
    called.assert_awaited_once()


def test_prepared_topology_includes_all_particles_and_never_active_design(tmp_path, monkeypatch):
    from backend.api import routes_oxdna, state
    from backend.core.oxdna_job import OxdnaJob
    (tmp_path / "topology.top").write_text("22378 329\n")
    monkeypatch.setattr(routes_oxdna, "_workspace", lambda: tmp_path)
    monkeypatch.setattr(OxdnaJob, "load", lambda *args: SimpleNamespace(job_dir=lambda _: tmp_path))
    monkeypatch.setattr(state, "get_or_404", forbidden)
    assert oxdna_planning.system_size("frozen")["n_particles"] == 22378
    (tmp_path / "topology.top").write_text("invalid\n")
    with pytest.raises(HTTPException, match="Prepared oxDNA topology"):
        oxdna_planning.system_size("frozen")


def test_runpod_dispatch_retains_operational_checks_without_namd_fit(monkeypatch):
    monkeypatch.setattr(oxdna_vram_preview, "preview", lambda _: {"available": False})
    monkeypatch.setattr(routes_md_runtime, "resolve_size", forbidden)
    monkeypatch.setattr(routes_runpod, "plan_options", forbidden)
    monkeypatch.setattr(runpod_preflight, "plan_execution", forbidden)
    monkeypatch.setattr(oxdna_planning, "system_size", lambda _: {"n_particles": 22378})
    monkeypatch.setattr(routes_md_runtime, "live_stock", AsyncMock(return_value={
        "NVIDIA RTX PRO 6000 Blackwell Server Edition": {"stock": "High", "on_demand": 0.74}}))
    monkeypatch.setattr(routes_runpod, "_SESSION", SimpleNamespace(
        network_volume_id=None, api_key=None, is_connected=lambda: False))
    monkeypatch.setattr(routes_runpod, "_volume_info", AsyncMock(return_value=None))
    monkeypatch.setattr(routes_runpod, "_s3_preflight", AsyncMock(return_value=(False, "not configured")))
    result = asyncio.run(routes_runpod.job_preview(routes_runpod.JobPreviewRequest(engine="oxdna")))
    assert result["n_particles"] == 22378
    assert all(g["eligible"] for g in result["gpus"])
    assert any(g["key"] == "NVIDIA H200" for g in result["gpus"])
    assert result["preflight"]["ok"] is False
    assert "n_atoms" not in result
    assert result["budget"]["estimated_usd"] is None
    assert all("memory" not in gpu and "total_cost" not in gpu for gpu in result["gpus"])
    checks = {c["key"]: c for c in result["preflight"]["checks"]}
    assert checks["oxdna_arch"]["ok"]
    # Global stock cannot establish capacity without a selected volume location.
    assert not checks["gpu_stock"]["ok"]
    assert not checks["api_key"]["ok"]
    assert "sizing" not in checks


def test_cluster_defaults_use_native_submission_resources():
    profile = cluster_config.load_profiles()["alpine"]
    defaults = cluster_defaults(profile)
    assert defaults["cores"] == 4
    assert defaults["walltime"] == "02:00:00"
    with pytest.raises(ValueError):
        cluster_defaults(profile, "nonexistent")
