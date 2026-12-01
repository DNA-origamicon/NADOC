"""Optional compiled transport must emit exactly the same bytes as Python."""
import random

import pytest

from backend.core import native_geometry_binary as binary


def test_compiled_metadata_packet_parity(monkeypatch):
    compiled = pytest.importorskip("backend.core._geometry_columns_native").classify
    rng = random.Random(20261130)
    cases = [[None] * 12, [True, False] * 8, ["α", None, "", "α"] * 8,
             ["a", 1, False, None] * 4, ["a", [1, 2]] * 8,
             [str(i) for i in range(257)], [str(i) for i in range(65537)]]
    cases += [[rng.choice([None, "a", "b", "é"]) for _ in range(127)] for _ in range(20)]
    for values in cases:
        monkeypatch.setattr(binary, "_classify_column", None)
        expected = binary.pack_geometry_binary({"column": values})
        monkeypatch.setattr(binary, "_classify_column", compiled)
        assert binary.pack_geometry_binary({"column": values}) == expected
