import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.core.runpod_api import RunpodCapacityError
from backend.core.runpod_preflight import normalize_gpu_stock
from backend.core.runpod_volume_stock import require_job_capacity, volume_stock


CATALOG = {"gpus": [{"id": "4090", "availability": "HIGH", "price": {"secure": 0.89}, "dataCenters": [
    {"id": "A", "availability": "NONE"}, {"id": "B", "availability": "LOW"},
]}]}


def test_global_stock_does_not_override_volume_location():
    stock = normalize_gpu_stock(CATALOG)
    assert volume_stock(stock, {"data_center_id": "A"})["4090"]["stock"] == "NONE"
    assert volume_stock(stock, {"data_center_id": "B"})["4090"]["stock"] == "LOW"
    assert volume_stock(stock, {"data_center_id": "C"})["4090"]["stock"] == "NONE"
    assert volume_stock(stock, None) is None
    assert stock["4090"]["stock"] == "High"


@pytest.mark.parametrize("center,available", [("A", False), ("B", True)])
def test_submission_rechecks_saved_volume_and_gpu(center, available):
    client = SimpleNamespace(list_network_volumes=AsyncMock(return_value=[
        {"id": "saved-volume", "data_center_id": center}]), _request=AsyncMock(return_value=CATALOG))
    job = SimpleNamespace(runpod_volume_id="saved-volume", runpod_gpu_key="4090", runpod_quoted_rate_usd_per_hour=0.89)
    if available:
        asyncio.run(require_job_capacity(client, job))
    else:
        with pytest.raises(RunpodCapacityError, match="selected volume"):
            asyncio.run(require_job_capacity(client, job))
    assert client._request.call_args.kwargs["params"]["product"] == "POD"


def test_changed_quote_requires_refresh_before_renting():
    client = SimpleNamespace(list_network_volumes=AsyncMock(return_value=[
        {"id": "saved-volume", "data_center_id": "B"}]), _request=AsyncMock(return_value=CATALOG))
    job = SimpleNamespace(runpod_volume_id="saved-volume", runpod_gpu_key="4090", runpod_quoted_rate_usd_per_hour=0.5)
    with pytest.raises(ValueError, match="price quote has changed"):
        asyncio.run(require_job_capacity(client, job))


def test_explicit_recheck_bypasses_cached_stock(monkeypatch):
    import time
    from backend.api import routes_md_runtime, routes_runpod
    from backend.core import runpod_preflight
    client = object()
    monkeypatch.setattr(routes_runpod, "_SESSION", SimpleNamespace(
        is_connected=lambda: True, api_key="test-key", require=lambda: client))
    monkeypatch.setattr(routes_md_runtime, "_stock_cache", {
        "session": id(client), "at": time.monotonic(), "stock": {"cached": {}}})
    fetch = AsyncMock(return_value={"fresh": {}})
    monkeypatch.setattr(runpod_preflight, "fetch_gpu_stock", fetch)
    assert asyncio.run(routes_md_runtime.live_stock()) == {"cached": {}}
    fetch.assert_not_awaited()
    assert asyncio.run(routes_md_runtime.live_stock(force=True)) == {"fresh": {}}
    fetch.assert_awaited_once()
