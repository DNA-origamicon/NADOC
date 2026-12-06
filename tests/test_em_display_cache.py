"""Trajectory EM display payloads are encoded once, off the request path."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import threading

import pytest

from backend.api import em_display_cache
from backend.api.em_display_cache import DisplayCache, WARM_AHEAD


@pytest.fixture
def encoder(monkeypatch):
    calls, gate = [], threading.Event()
    gate.set()
    import backend.api.em_trajectory_jobs as jobs
    def encode(path, ordinal):
        gate.wait(5)
        calls.append(ordinal)
        if ordinal >= 100:
            raise IndexError('not committed')
        return f'{{"ordinal":{ordinal}}}'.encode()
    monkeypatch.setattr(jobs, 'encode_frame', encode)
    return calls, gate


def run(coro):
    return asyncio.run(coro)


def test_each_frame_is_encoded_once_and_served_from_disk(tmp_path, encoder):
    calls, _ = encoder
    volumes = tmp_path/'archive'/'volumes'; volumes.mkdir(parents=True)
    cache = DisplayCache(lambda: ThreadPoolExecutor(2))
    async def scenario():
        first = await asyncio.gather(cache.get(volumes, 3), cache.get(volumes, 3))
        again = await cache.get(volumes, 3)
        return first, again
    try:
        (a, b), again = run(scenario())
    finally:
        cache.shutdown()
    assert a == b == again and a.read_bytes() == b'{"ordinal":3}'
    assert calls == [3]


def test_uncommitted_frame_raises_index_error_for_404(tmp_path, encoder):
    volumes = tmp_path/'v'; volumes.mkdir()
    cache = DisplayCache(lambda: ThreadPoolExecutor(1))
    try:
        with pytest.raises(IndexError):
            run(cache.get(volumes, 100))
    finally:
        cache.shutdown()
    assert not DisplayCache.path(volumes, 100).exists()


def test_warming_is_bounded_and_skips_encoded_frames(tmp_path, encoder):
    calls, gate = encoder
    volumes = tmp_path/'v'; volumes.mkdir()
    cache = DisplayCache(lambda: ThreadPoolExecutor(1))
    async def scenario():
        gate.clear()
        started = cache.warm(volumes, range(20))
        again = cache.warm(volumes, range(20))
        gate.set()
        await asyncio.gather(*list(cache._pending.values()), return_exceptions=True)
        later = cache.warm(volumes, range(20))
        await asyncio.gather(*list(cache._pending.values()), return_exceptions=True)
        return started, again, later
    try:
        started, again, later = run(scenario())
    finally:
        cache.shutdown()
    assert started == WARM_AHEAD and again == 0
    assert later == WARM_AHEAD and sorted(calls) == list(range(2 * WARM_AHEAD))


def test_encoding_never_recreates_a_deleted_archive(tmp_path, encoder):
    volumes = tmp_path/'gone'/'volumes'
    with pytest.raises(FileNotFoundError):
        em_display_cache._encode_to_file(str(volumes), 1, str(DisplayCache.path(volumes, 1)))
    assert not (tmp_path/'gone').exists()


def test_multiple_archives_cannot_fill_executor_with_speculative_work(tmp_path, encoder):
    _, gate = encoder
    archives = [tmp_path / str(i) / 'volumes' for i in range(8)]
    for folder in archives:
        folder.mkdir(parents=True)
    cache = DisplayCache(lambda: ThreadPoolExecutor(1))
    async def scenario():
        gate.clear()
        try:
            started = sum(cache.warm(folder, range(20)) for folder in archives)
            assert started == WARM_AHEAD
        finally:
            gate.set()
            await asyncio.gather(*list(cache._pending.values()), return_exceptions=True)
    try:
        run(scenario())
    finally:
        cache.shutdown()


def test_forget_then_immediate_retry_cannot_reuse_cancelled_future(tmp_path):
    from concurrent.futures import Future
    class HeldExecutor:
        def __init__(self):
            self.jobs = []
        def submit(self, *args):
            future = Future()
            self.jobs.append(future)
            return future
        def shutdown(self, **kwargs):
            for job in self.jobs:
                job.cancel()
    executor = HeldExecutor()
    cache = DisplayCache(lambda: executor)
    async def scenario():
        try:
            first = cache._submit(tmp_path, 0)
            cache.forget(tmp_path)
            second = cache._submit(tmp_path, 0)
            assert second is not first
            await asyncio.sleep(0)  # obsolete completion callbacks must not evict retry
            assert cache._pending[(str(tmp_path), 0)] is second
        finally:
            cache.shutdown()
            await asyncio.sleep(0)
    run(scenario())


def test_failed_atomic_publish_cleans_temporary_payload(tmp_path, encoder, monkeypatch):
    volumes = tmp_path / 'volumes'; volumes.mkdir()
    target = DisplayCache.path(volumes, 1)
    def fail(*_):
        raise OSError('disk failure')
    monkeypatch.setattr(em_display_cache.os, 'replace', fail)
    with pytest.raises(OSError, match='disk failure'):
        em_display_cache._encode_to_file(str(volumes), 1, str(target))
    assert list(target.parent.iterdir()) == []
