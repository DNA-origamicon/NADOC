"""Optional cache contention must not abort rendering or authoring."""
import sqlite3

import pytest

from backend.library import corner_runtime_store as cache


@pytest.mark.parametrize("error", [sqlite3.OperationalError("database is locked"), OSError("disk unavailable")])
def test_unavailable_cache_write_is_disposable(monkeypatch, error):
    def unavailable():
        raise error
    monkeypatch.setattr(cache, "_connect", unavailable)
    assert cache.save("feature-selection", {"status": "placement-donor", "rows": []}) is False
    assert cache.load("feature-selection") is None


def test_successful_write_and_validated_status_preserved(tmp_path, monkeypatch):
    monkeypatch.setenv("NADOC_DISPLAY_CACHE_DIR", str(tmp_path))
    assert cache.save("same", {"status": "validated"}) is True
    assert cache.save("same", {"status": "placement-donor"}) is True
    assert cache.load("same")["status"] == "validated"
