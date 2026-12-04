"""Bounded, disposable cache of exact DCD prefix frames, before any alignment.

One small block per reader in memory. Only requested frames are read; partial
blocks are merged atomically across processes. Background trajectory preparation
uses the same reader and therefore fills this cache without an extra scan.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import tempfile
import threading
import zipfile

import numpy as np

_LOG = logging.getLogger(__name__)
BLOCK_FRAMES = 32
BLOCK_BYTES = 8 * 1024**2
CACHE_BYTES = 512 * 1024**2
FREE_BYTES = 64 * 1024**2
VERSION = 1


def _stat_identity(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def _stamp(path):
    return _stat_identity(Path(path).stat())


def _root(path):
    if os.environ.get("NADOC_MD_PREFIX_CACHE") == "0":
        return None
    configured = os.environ.get("NADOC_MD_PREFIX_CACHE_DIR")
    if configured:
        return Path(configured)
    for parent in Path(path).resolve().parents:
        if (parent / "job.json").is_file():
            return parent / "analysis_cache" / "dna_prefix"
    return None


class CachedPrefixFile:
    """Wrap a fixed-layout DCD reader; keep its exact float32/float64 values."""

    def __init__(self, reader, root):
        self.reader = reader
        self.root = Path(root)
        self.source = Path(reader.path).resolve()
        self.stamp = _stamp(self.source)
        self.n = reader.prefix_atoms
        self.count = max(1, min(BLOCK_FRAMES, BLOCK_BYTES // (self.n * 12 + 50)))
        self.enabled = (
            self.n * 12 + 50 <= BLOCK_BYTES
            and _stat_identity(os.fstat(reader.fd)) == self.stamp
        )
        self.key = hashlib.sha256(
            json.dumps(
                [VERSION, str(self.source), self.stamp, self.n, self.count]
            ).encode()
        ).hexdigest()
        self.block = None
        self.data = None
        self.dirty = False
        self.lock = threading.RLock()
        self.warned = False
        self.stats = dict(source_reads=0, cache_hits=0, block_reads=0, block_writes=0)

    def __getattr__(self, name):
        return getattr(self.reader, name)

    def _path(self, block):
        return self.root / f"{self.key}-{block}.npz"

    def _empty(self):
        return dict(
            xyz=np.zeros((self.count, self.n, 3), dtype=np.float32),
            dimensions=np.zeros((self.count, 6), dtype=np.float64),
            valid=np.zeros(self.count, dtype=bool),
            cell=np.zeros(self.count, dtype=bool),
        )

    def _load(self, path):
        expected = self.count * (self.n * 12 + 50)
        try:
            if not path.exists():
                return None
            # Check ZIP expansion before NumPy allocates any arrays. CRC is checked
            # when each array is read; damaged cache files are ordinary misses.
            if path.stat().st_size > expected + 8192:
                return None
            with zipfile.ZipFile(path) as archive:
                if sum(info.file_size for info in archive.infolist()) > expected + 8192:
                    return None
            with np.load(path, allow_pickle=False) as saved:
                data = {k: saved[k] for k in ("xyz", "dimensions", "valid", "cell")}
            shapes = {
                "xyz": (self.count, self.n, 3),
                "dimensions": (self.count, 6),
                "valid": (self.count,),
                "cell": (self.count,),
            }
            dtypes = {
                "xyz": np.dtype("float32"),
                "dimensions": np.dtype("float64"),
                "valid": np.dtype("bool"),
                "cell": np.dtype("bool"),
            }
            if any(
                data[k].shape != shapes[k] or data[k].dtype != dtypes[k] for k in data
            ):
                return None
            self.stats["block_reads"] += 1
            return data
        except (OSError, ValueError, EOFError, KeyError, zipfile.BadZipFile):
            return None

    def _unchanged(self):
        try:
            unchanged = _stamp(self.source) == self.stamp
        except OSError:
            unchanged = False
        if self.enabled and not unchanged:
            # A running/resumed download changed the source. Keep the ordinary
            # reader's behavior but stop using/publishing this snapshot's cache.
            self.enabled = False
            self.data = None
            self.dirty = False
        return self.enabled

    def _flush(self):
        if not self.dirty or not self._unchanged():
            return
        import fcntl

        temp = None
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with (self.root / ".lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                # Only cache-owned temporary files; the lock excludes live writers.
                for orphan in self.root.glob(".prefix-write-*"):
                    orphan.unlink(missing_ok=True)
                path = self._path(self.block)
                existing = self._load(path)
                data = self.data
                if existing is not None:
                    missing = existing["valid"] & ~data["valid"]
                    for key in data:
                        data[key][missing] = existing[key][missing]
                size = sum(a.nbytes for a in data.values()) + 8192
                if shutil.disk_usage(self.root).free < size + FREE_BYTES:
                    raise OSError("insufficient free space for DNA prefix cache")
                fd, temp = tempfile.mkstemp(prefix=".prefix-write-", dir=self.root)
                with os.fdopen(fd, "wb") as out:
                    np.savez(out, **data)
                if not self._unchanged():
                    return
                os.replace(temp, path)
                self.stats["block_writes"] += 1
                entries = sorted(
                    self.root.glob("*.npz"),
                    key=lambda p: p.stat().st_mtime_ns,
                    reverse=True,
                )
                total = 0
                for entry in entries:
                    total += entry.stat().st_size
                    if total > CACHE_BYTES:
                        entry.unlink(missing_ok=True)
                self.dirty = False
        except OSError as exc:
            if not self.warned:
                _LOG.warning(
                    "DNA prefix cache unavailable; using source trajectory: %s", exc
                )
                self.warned = True
            self.enabled = False
            self.dirty = False
        finally:
            if temp is not None:
                Path(temp).unlink(missing_ok=True)

    def frame(self, index):
        with self.lock:
            if index < 0 or index >= self.reader.n_frames:
                raise IndexError(index)
            if not self._unchanged():
                self.stats["source_reads"] += 1
                return self.reader.frame(index)
            block, row = divmod(index, self.count)
            if self.block != block:
                self._flush()
                if not self.enabled:
                    self.stats["source_reads"] += 1
                    return self.reader.frame(index)
                self.block = block
                self.data = self._load(self._path(block))
                if self.data is None:
                    self.data = self._empty()
            if not self.data["valid"][row]:
                xyz, dims = self.reader.frame(index)
                self.stats["source_reads"] += 1
                self.data["xyz"][row] = xyz
                if dims is not None:
                    self.data["dimensions"][row] = dims
                self.data["cell"][row] = dims is not None
                self.data["valid"][row] = True
                self.dirty = True
            else:
                self.stats["cache_hits"] += 1
            # A caller must not be able to modify the persistent/raw frame buffer.
            return (
                self.data["xyz"][row].copy(),
                self.data["dimensions"][row].copy() if self.data["cell"][row] else None,
            )

    def close(self):
        with self.lock:
            try:
                self._flush()
            finally:
                self.reader.close()


def cache_prefix_chain(chain):
    """Only real job readers (or an explicit cache directory) get disk caches."""
    for i, reader in enumerate(chain.readers):
        if getattr(reader, "compact", False):
            continue
        root = _root(reader.path)
        if root is not None:
            chain.readers[i] = CachedPrefixFile(reader, root)
    return chain
