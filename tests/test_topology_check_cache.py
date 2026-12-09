"""Exact topology inputs, mutable caller isolation, and numeric solve reuse."""
from backend.core.models import Design, Strand, Domain, Direction, LatticeType
from backend.core.cluster_components import lattice_cluster_graph
from backend.core.occupancy import occupancy_conflicts
from tests.test_cluster_components import helix


def test_graph_reuses_sequence_changes_and_invalidates_frame_changes(monkeypatch):
    import backend.core.cluster_components as module
    original = module.crossover_neighbor
    calls = []
    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(module, 'crossover_neighbor', counted)
    design = Design(lattice_type=LatticeType.SQUARE, helices=[helix('cache-a', 0, 0), helix('cache-b', 0, 1)])
    first = lattice_cluster_graph(design)
    count = len(calls)
    assert count > 0
    first['cache-a'].clear()
    assert lattice_cluster_graph(design)['cache-a'] == {'cache-b'}
    assert len(calls) == count
    design.helices[1].lattice_frame_id = 'different'
    assert lattice_cluster_graph(design)['cache-a'] == set()
    assert len(calls) > count


def test_occupancy_invalidates_in_place_domain_and_reference_changes():
    design = Design(strands=[Strand(id='cache-s', domains=[Domain(helix_id='h', start_bp=0, end_bp=3, direction=Direction.FORWARD)]),
                             Strand(id='cache-t', domains=[Domain(helix_id='h', start_bp=4, end_bp=6, direction=Direction.FORWARD)])])
    assert occupancy_conflicts(design)[1] == 0
    design.strands[1].domains[0].start_bp = 3
    rows, total = occupancy_conflicts(design)
    assert total == 1
    rows[0]['strand_ids'].clear()
    assert occupancy_conflicts(design)[0][0]['strand_ids'] == ['cache-s', 'cache-t']
    design.strands[1].is_reference = True
    assert occupancy_conflicts(design)[1] == 0


def test_numeric_routing_cache_reuses_only_completed_exact_problems():
    import numpy as np
    from scipy.optimize import milp, Bounds, LinearConstraint, OptimizeResult
    from scipy.sparse import csc_matrix
    from backend.core.routing_solve_cache import solve
    calls = []
    def counted(*args, **kwargs):
        calls.append(1)
        return milp(*args, **kwargs)
    objective = np.array([1.])
    args = dict(integrality=np.ones(1), bounds=Bounds([0.], [2.]),
                constraints=LinearConstraint(csc_matrix([[1.]]), [1.], [2.]), options={'time_limit': 5.})
    first = solve(counted, objective, **args)
    assert first.status == 0 and first.x[0] == 1
    first.x[0] = 99
    args['options']['time_limit'] = 4.
    assert solve(counted, objective, **args).x[0] == 1
    assert len(calls) == 1
    args['constraints'] = LinearConstraint(csc_matrix([[1.]]), [2.], [2.])
    assert solve(counted, objective, **args).x[0] == 2
    assert len(calls) == 2
    def timeout(*args, **kwargs):
        calls.append(1)
        return OptimizeResult(status=1, x=None, message='Time limit reached')
    solve(timeout, objective, **args)
    solve(timeout, objective, **args)
    assert len(calls) == 4
