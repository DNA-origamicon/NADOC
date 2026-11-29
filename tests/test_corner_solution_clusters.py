import numpy as np
import pytest
from experiments.corner_solution_clusters import bounded_clusters


def test_clusters_do_not_chain_together_incompatible_endpoints():
    distances = np.array([[0,.6,1.2],[.6,0,.6],[1.2,.6,0]])
    groups = bounded_clusters(distances)
    assert sorted(map(len,groups)) == [1,2]
    for members in groups:
        assert distances[np.ix_(members,members)].max() <= 1


def test_topology_incompatibility_and_identical_solution_classes():
    distances = np.array([[0,0,np.inf],[0,0,np.inf],[np.inf,np.inf,0]])
    assert bounded_clusters(distances) == [[0,1],[2]]
    assert bounded_clusters(np.zeros((0,0))) == []
    assert bounded_clusters(np.zeros((1,1))) == [[0]]
    with pytest.raises(ValueError):
        bounded_clusters([[0,.1],[.2,0]])
