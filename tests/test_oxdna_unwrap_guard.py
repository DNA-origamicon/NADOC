"""Periodic display reconstruction must never cut a real covalent chain."""
from types import SimpleNamespace

import numpy as np
import pytest

from backend.physics import oxdna_interface as ox


def fixture(monkeypatch, *, copies=False):
    forward = [("h", i, "FORWARD") for i in range(6)]
    reverse = [("h", i, "REVERSE") for i in (0, 5)]
    keys = forward + reverse
    bonds = list(zip(forward, forward[1:])) + [tuple(reverse)]
    if copies:
        keys = [(*k, 0) for k in keys]
        bonds = [( (*a, 0), (*b, 0)) for a, b in bonds]
    monkeypatch.setattr(ox, "_backbone_adjacency_pairs", lambda d: iter(bonds))
    frame = {k: {"backbone_position": np.array([x, 0., 0.]),
                 "a1": np.array([1., 0., 0.]), "a3": np.array([0., 0., 1.])}
             for k, x in zip(keys, [0, .6, 1.2, 1.8, 2.4, 3., 0, 4.2])}
    return SimpleNamespace(), frame, bonds, np.array([4.8, 4.8, 4.8])


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("align", [False, True])
def test_melted_wc_cycle_cannot_tear_covalent_chain(monkeypatch, cached, align):
    design, frame, bonds, box = fixture(monkeypatch)
    plan = ox._build_unwrap_plan(frame, design)
    legacy = ox._apply_unwrap_plan(frame, frame, box, plan)
    # This is the actual failure: the WC traversal creates a box-sized bond.
    assert max(np.linalg.norm(legacy[a] - legacy[b]) for a, b in bonds) > 4
    original = {k: v["backbone_position"].copy() for k, v in frame.items()}
    for _ in range(2):  # exercise reusable topology state
        result = ox.unwrap_align_to_reference(frame, frame, design, box,
                                              plan=plan if cached else None, align=align)
        for a, b in bonds:
            assert np.linalg.norm(result[a]["backbone_position"] - result[b]["backbone_position"]) == pytest.approx(.6)
        for k in frame:
            np.testing.assert_array_equal(frame[k]["backbone_position"], original[k])
            assert np.linalg.norm(result[k]["a1"]) == pytest.approx(1)


def test_valid_images_and_physical_stretch_are_not_changed(monkeypatch):
    design, frame, bonds, box = fixture(monkeypatch, copies=True)
    # No assumed WC edges for these insertion-copy keys. One stretched bond is
    # still shorter than half a box; the guard must not "relax" it.
    frame[bonds[0][0]]["backbone_position"][1] = 1.2
    plan = ox._build_unwrap_plan(frame, design)
    expected = ox._apply_unwrap_plan(frame, frame, box, plan)
    result = ox.unwrap_align_to_reference(frame, frame, design, box, plan=plan, align=False)
    for k in frame:
        np.testing.assert_array_equal(result[k]["backbone_position"], expected[k])


def test_collapsed_loop_keys_are_guarded(monkeypatch):
    design, frame, bonds, box = fixture(monkeypatch)
    monkeypatch.setattr(ox, "_backbone_adjacency_pairs",
                        lambda d: iter([((*a, 0), (*b, 0)) for a, b in bonds]))
    result = ox.unwrap_align_to_reference(frame, frame, design, box, align=False)
    assert max(np.linalg.norm(result[a]["backbone_position"] - result[b]["backbone_position"])
               for a, b in bonds) == pytest.approx(.6)


def test_extra_points_receive_same_repaired_alignment(monkeypatch):
    design, frame, bonds, box = fixture(monkeypatch)
    result, extra = ox.unwrap_align_to_reference(frame, frame, design, box, align=False,
                                               extra_points=[[0., 0., 0.]])
    assert np.isfinite(extra).all()
    assert max(np.linalg.norm(result[a]["backbone_position"] - result[b]["backbone_position"])
               for a, b in bonds) == pytest.approx(.6)


def test_repair_retains_explicit_gold_graft(monkeypatch):
    design, frame, bonds, box = fixture(monkeypatch)
    gold = ("__gold__", 0, "CORE")
    graft = bonds[-1][1]
    adjacent = ox._build_unwrap_adjacency(frame, design)
    frame[gold] = {**frame[graft], "backbone_position": np.array([4.2, .3, 0.])}
    adjacent[gold] = [graft]
    adjacent[graft].append(gold)
    monkeypatch.setattr(ox, "_build_unwrap_adjacency", lambda *args: adjacent)
    result = ox.unwrap_align_to_reference(frame, frame, design, box, align=False)
    np.testing.assert_allclose(result[gold]["backbone_position"] - result[graft]["backbone_position"], [0, .3, 0])
