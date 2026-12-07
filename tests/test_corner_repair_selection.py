"""Repair search must cover defects without silently moving fixed neighbours."""
from scripts.study_corner_repair_pilot import covering_subsets, connected_groups


def test_minimum_cover_preserves_unselected_neighbours():
    nodes=[2,6,10,14]
    owners=[[2],[2],[10],[10]]
    assert list(covering_subsets(nodes,owners))==[(2,10),(2,6,10),(2,10,14),(2,6,10,14)]
    interactions=[[2],[2,6],[10],[10,14]]
    assert connected_groups([2,10],interactions)==[[2],[10]]
    assert connected_groups(nodes,interactions)==[[2,6],[10,14]]
    assert list(covering_subsets(nodes,[[]]))==[]
