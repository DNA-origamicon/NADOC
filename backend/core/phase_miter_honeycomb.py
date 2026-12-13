"""Honeycomb Phase-Aware Miter coefficient bank, version 1.

Each turn and pivot phase has 16 staggered depths and 128 paths. The five
uniform assignments share one solution per depth and role across columns.
The mixed template retains all 128. Each index addresses six absolute joint
rotations per residue, applied to the downstream chain in chemical order.
"""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import numpy as np

DIGEST = "3ccc5dcac72bd9bb5b6aba1b7c6ddab5da44c11e83b3e698d0cdc32377a00398"
PERIOD = 21
REFERENCE = 315


@lru_cache(maxsize=1)
def table():
    from backend.core.phase_miter import table as square_table

    raw = (Path(__file__).with_name("data") / "phase_miter_hc_v1.bin").read_bytes()
    if raw[:8] != b"NADHC001" or sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Honeycomb Phase-Aware Miter v1 table failed its integrity check.")
    offset = 8

    def read(dtype, *shape):
        nonlocal offset
        view = np.frombuffer(raw, dtype, count=int(np.prod(shape)), offset=offset).reshape(shape)
        offset += view.nbytes
        return view

    # Trims also feed the local slider guide. Deep setbacks exceed one byte.
    cuts = read("<u2", 630, 8, 2, 4).astype(int)
    master = read("<f8", 2, 2, PERIOD, 4, 22, 3)
    index = read("<i4", 630, 128, 6)
    shared = square_table()
    return SimpleNamespace(cuts=cuts, master=master, index=index,
                           torsions=np.frombuffer(raw, "<f8", offset=offset),
                           body=shared.body, counts=shared.counts, cosine=shared.cosine)
