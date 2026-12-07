"""Necessary graph obstructions must not be confused with bounded search."""
from types import SimpleNamespace

from backend.core.scaffold_route_failures import routing_failure, seamless_obstruction


def graph(arcs):
    nodes = [(str(i), 0, 'FORWARD') for i in range(6)]
    edges = [(nodes[a], nodes[b]) for a, b in arcs]
    design = SimpleNamespace(helices=[SimpleNamespace(id=str(i), label=str(10+i)) for i in range(6)])
    return dict(design=design, edges=edges, junctions=dict.fromkeys(range(len(edges))), originals=set(nodes))


def test_forced_subcycle_uses_visible_labels():
    data = graph([(0, 1), (1, 0), (1, 2), (2, 1), (2, 3), (3, 4), (4, 5), (5, 2)])
    assert seamless_obstruction(**data) == (
        'End turns force a separate scaffold loop through helices 10, 11; '
        'it cannot reach the remaining tracks without an interior seam.')


def test_complete_cycle_is_not_rejected():
    assert seamless_obstruction(**graph([(i, (i+1) % 6) for i in range(6)])) is None


def test_search_bound_does_not_claim_infeasibility():
    data = graph([(i, (i+1) % 6) for i in range(6)])
    message = routing_failure(SimpleNamespace(status=1, message='Iteration limit reached'),
                              bond_label='Corner', seams=False, **data)
    assert 'does not prove' in message and 'infeasible' not in message


def test_proven_infeasibility_is_scoped_to_available_candidates():
    data = graph([(i, (i+1) % 6) for i in range(6)])
    message = routing_failure(SimpleNamespace(status=2, message='Infeasible'),
                              bond_label='Corner', seams=False, **data)
    assert 'one-period end-extension bounds' in message and 'Use Seamed' in message
