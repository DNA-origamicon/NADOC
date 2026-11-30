"""Exact raw-coordinate caching, invalidation, resource bounds and read-ahead."""

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import threading

import numpy as np
import pytest

from backend.core import md_prefix_cache as cache
from backend.core.dcd_fast import write_trajectory
from backend.core.md_trajectory import _DcdPrefixFile, _DcdPrefixChain
from backend.core.md_read_ahead import read_ahead


def fixture(tmp_path, n=70):
    path = tmp_path / "source.dcd"
    frames = np.random.default_rng(7).normal(size=(n, 12, 3)).astype(np.float32)
    write_trajectory(path, 12, iter(frames), n)
    return path, frames


def reader(path, root, prefix=8):
    return cache.CachedPrefixFile(_DcdPrefixFile(path, prefix), root)


def test_reopen_uses_only_compact_blocks_and_exact_values(tmp_path):
    path, frames = fixture(tmp_path)
    root = tmp_path / "cache"
    first = reader(path, root)
    for index in range(5, 65):
        xyz, _dims = first.frame(index)
        np.testing.assert_array_equal(xyz, frames[index, :8])
    first.close()
    assert first.stats["source_reads"] == 60  # no unrequested boundary frames
    second = reader(path, root)
    second.reader.frame = lambda _i: pytest.fail("warm cache reread the DCD")
    for index in range(5, 65):
        xyz, _ = second.frame(index)
        np.testing.assert_array_equal(xyz, frames[index, :8])
        xyz[:] = -100  # caller mutations cannot poison a cached frame
        np.testing.assert_array_equal(second.frame(index)[0], frames[index, :8])
    second.close()
    assert second.stats["block_reads"] == 3
    assert not list(root.glob(".prefix-write-*"))


def test_changed_source_invalidates_open_and_reopened_reader(tmp_path):
    path, frames = fixture(tmp_path)
    root = tmp_path / "cache"
    old = reader(path, root)
    old.frame(0)
    old._flush()
    previous_key = old.key
    frames += 3
    write_trajectory(path, 12, iter(frames), len(frames))
    np.testing.assert_array_equal(old.frame(0)[0], frames[0, :8])
    assert not old.enabled
    old.close()
    new = reader(path, root)
    assert new.key != previous_key
    np.testing.assert_array_equal(new.frame(0)[0], frames[0, :8])
    assert new.stats["source_reads"] == 1
    new.close()


def test_prefix_count_is_part_of_cache_identity(tmp_path):
    path, frames = fixture(tmp_path)
    a, b = reader(path, tmp_path / "cache", 4), reader(path, tmp_path / "cache", 8)
    a.frame(0)
    a.close()
    assert a.key != b.key
    np.testing.assert_array_equal(b.frame(0)[0], frames[0, :8])
    b.close()


def test_interleaved_writers_merge_partial_blocks(tmp_path):
    path, frames = fixture(tmp_path)
    root = tmp_path / "cache"
    a, b = reader(path, root), reader(path, root)
    a.frame(1)
    b.frame(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda r: r.close(), (a, b)))
    c = reader(path, root)
    c.reader.frame = lambda _i: pytest.fail("partial cache coverage lost")
    for index in (1, 2):
        np.testing.assert_array_equal(c.frame(index)[0], frames[index, :8])
    c.close()


def test_corrupt_cache_is_rebuilt_from_source(tmp_path):
    path, frames = fixture(tmp_path)
    root = tmp_path / "cache"
    a = reader(path, root)
    a.frame(1)
    a.close()
    target = next(root.glob("*.npz"))
    target.write_bytes(b"not a valid block")
    b = reader(path, root)
    np.testing.assert_array_equal(b.frame(1)[0], frames[1, :8])
    assert b.stats["source_reads"] == 1
    b.close()


def test_disk_budget_and_low_space_fallback(tmp_path, monkeypatch):
    path, frames = fixture(tmp_path)
    root = tmp_path / "cache"
    a = reader(path, root)
    a.frame(0)
    a.close()
    monkeypatch.setattr(
        cache, "CACHE_BYTES", next(root.glob("*.npz")).stat().st_size + 100
    )
    a = reader(path, root)
    a.frame(40)
    a.close()
    assert sum(p.stat().st_size for p in root.glob("*.npz")) <= cache.CACHE_BYTES
    monkeypatch.setattr(cache.shutil, "disk_usage", lambda _p: SimpleNamespace(free=0))
    b = reader(path, root)
    np.testing.assert_array_equal(b.frame(5)[0], frames[5, :8])
    b.close()  # optional cache failures must not fail analysis
    assert not b.enabled
    assert not list(root.glob(".prefix-write-*"))


def test_periodic_box_roundtrips_without_float32_rounding(tmp_path):
    from tests.test_dcd_fast import _write_dcd

    path = _write_dcd(tmp_path, 12, 3)
    original = _DcdPrefixFile(path, 8)
    expected = [original.frame(i) for i in range(3)]
    original.close()
    for _ in range(2):
        a = reader(path, tmp_path / "cache")
        for i, (xyz, dims) in enumerate(expected):
            actual = a.frame(i)
            np.testing.assert_array_equal(actual[0], xyz)
            np.testing.assert_array_equal(actual[1], dims)
        a.close()


def test_chain_installation_and_explicit_optout(tmp_path, monkeypatch):
    path, _ = fixture(tmp_path)
    monkeypatch.setenv("NADOC_MD_PREFIX_CACHE_DIR", str(tmp_path / "cache"))
    chain = cache.cache_prefix_chain(_DcdPrefixChain([path, path], 8))
    assert all(isinstance(r, cache.CachedPrefixFile) for r in chain.readers)
    np.testing.assert_array_equal(chain.frame(1)[0], chain.frame(71)[0])
    chain.close()
    monkeypatch.setenv("NADOC_MD_PREFIX_CACHE", "0")
    chain = cache.cache_prefix_chain(_DcdPrefixChain([path], 8))
    assert isinstance(chain.readers[0], _DcdPrefixFile)
    chain.close()


def test_read_ahead_retains_current_frame_and_overlaps_only_next():
    calls = []
    next_started, release = threading.Event(), threading.Event()

    class Reader:
        def frame(self, index):
            calls.append(index)
            if index == 2:
                next_started.set()
                assert release.wait(timeout=5)
            return np.array([index])

    original = Reader()
    ctx = {"dcd_prefix": original}
    try:
        with read_ahead(ctx, [1, 2, 3]):
            np.testing.assert_array_equal(ctx["dcd_prefix"].frame(1), [1])
            assert next_started.wait(timeout=5)
            np.testing.assert_array_equal(ctx["dcd_prefix"].frame(1), [1])
            assert calls == [1, 2]
            release.set()
            np.testing.assert_array_equal(ctx["dcd_prefix"].frame(2), [2])
            np.testing.assert_array_equal(ctx["dcd_prefix"].frame(3), [3])
    finally:
        release.set()
    assert ctx["dcd_prefix"] is original
    assert calls == [1, 2, 3]


def test_large_prefix_bypasses_cache_without_allocating_block(tmp_path, monkeypatch):
    path, frames = fixture(tmp_path)
    monkeypatch.setattr(cache, "BLOCK_BYTES", 64)
    a = reader(path, tmp_path / "cache")
    assert not a.enabled
    np.testing.assert_array_equal(a.frame(0)[0], frames[0, :8])
    a.close()
    assert not (tmp_path / "cache").exists()


def test_interrupted_write_is_discarded_without_losing_good_frames(tmp_path):
    path, frames = fixture(tmp_path)
    root = tmp_path / "cache"
    a = reader(path, root)
    a.frame(1)
    a.close()
    orphan = root / ".prefix-write-interrupted"
    orphan.write_bytes(b"partial write")
    b = reader(path, root)
    b.frame(2)
    b.close()
    assert not orphan.exists()
    c = reader(path, root)
    c.reader.frame = lambda _i: pytest.fail("valid cache discarded with orphan")
    for index in (1, 2):
        np.testing.assert_array_equal(c.frame(index)[0], frames[index, :8])
    c.close()


def test_cache_never_publishes_frames_after_source_changes_during_read(tmp_path):
    path, _frames = fixture(tmp_path)
    root = tmp_path / "cache"
    a = reader(path, root)
    raw = a.reader.frame

    def changed(index):
        result = raw(index)
        with path.open("ab") as output:
            output.write(b"growing")
        return result

    a.reader.frame = changed
    a.frame(1)
    a.close()
    assert not a.enabled
    assert not list(root.glob("*.npz"))


def test_replaced_path_between_open_and_cache_setup_is_not_misidentified(tmp_path):
    path, frames = fixture(tmp_path)
    original = _DcdPrefixFile(path, 8)
    path.rename(tmp_path / "old.dcd")
    write_trajectory(path, 12, iter(frames + 20), len(frames))
    root = tmp_path / "cache"
    a = cache.CachedPrefixFile(original, root)
    assert not a.enabled  # open descriptor belongs to the previous source inode
    np.testing.assert_array_equal(a.frame(1)[0], frames[1, :8])
    a.close()
    assert not list(root.glob("*.npz"))
