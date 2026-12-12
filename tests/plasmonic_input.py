"""Optional local benchmark input; no source design is distributed by these tests."""

import hashlib
from pathlib import Path

import pytest

PLASMONIC_PATH = Path(__file__).resolve().parents[1] / 'workspace/Plasmonic_strain_gauge.nadoc'
PLASMONIC_SHA256 = 'c0d31366225ada056190e68a0f892520c04ba0dc4c9a26573777a4497144f20e'


def read_plasmonic_input(path=PLASMONIC_PATH):
    """Skip only a missing local input; changed or unreadable inputs must fail."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        pytest.skip(f'optional local Plasmonic benchmark input is absent: {path}')
    assert hashlib.sha256(raw).hexdigest() == PLASMONIC_SHA256, (
        f'Plasmonic benchmark input differs from the qualified source: {path}'
    )
    return raw
