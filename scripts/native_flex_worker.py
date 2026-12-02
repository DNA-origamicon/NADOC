"""Benchmark-only adapter to the compiled pose-first PBC executable.

No application dispatch is changed. The existing Python extraction, alignment,
statistics, and result formatting remain the reference implementation.
"""

from __future__ import annotations

import struct
import subprocess
from pathlib import Path

import numpy as np


class NativeFlexWorker:
    def __init__(self, executable: Path):
        self.process = subprocess.Popen(
            [str(Path(executable).resolve())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def close(self):
        if self.process.stdin:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
        self.process.stderr.close()

    def reassemble(
        self, p_box, box_nm, eq_pos, eq_centroid, rigid_mask, snap_mask, strand_ids=None
    ):
        from backend.core.atomistic_to_nadoc import _strand_runs

        p = np.asarray(p_box, dtype="<f8")
        eq = np.asarray(eq_pos, dtype="<f8")
        box = np.asarray(box_nm, dtype="<f8")
        center = np.asarray(eq_centroid, dtype="<f8")
        n = len(p)
        if n > 10_000_000 or p.shape != (n, 3) or eq.shape != p.shape:
            raise ValueError("invalid coordinate shape or atom limit")
        if box.shape != (3,) or center.shape != (3,):
            raise ValueError("box and centroid must have three components")
        if not all(np.isfinite(a).all() for a in (p, eq, box, center)):
            raise ValueError("native worker requires finite inputs")
        rigid = (
            np.ones(n, dtype="u1")
            if rigid_mask is None
            else np.asarray(rigid_mask, dtype="u1")
        )
        snap = (
            np.ones(n, dtype="u1")
            if snap_mask is None
            else np.asarray(snap_mask, dtype="u1")
        )
        if rigid.shape != (n,) or snap.shape != (n,):
            raise ValueError("invalid mask shape")
        starts = np.zeros(n, dtype="u1")
        if n:
            for start, _end in _strand_runs(p, box, strand_ids):
                starts[start] = 1
        payload = b"".join(
            [struct.pack("<I", n)]
            + [a.tobytes(order="C") for a in (box, center, p, eq, rigid, snap, starts)]
        )
        self.process.stdin.write(payload)
        self.process.stdin.flush()
        expected = n * 24 + 24
        result = self.process.stdout.read(expected)
        if len(result) != expected:
            raise RuntimeError(
                "native flex worker exited or returned an incomplete frame"
            )
        out = np.frombuffer(result, dtype="<f8")
        return out[: n * 3].reshape(n, 3).copy(), out[n * 3 :].copy()
