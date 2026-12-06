"""Connectivity partitions preserve strand paths, complements and stable numbering."""
from types import SimpleNamespace

from backend.core.join_t_connectivity import components
from backend.core.models import Direction, Domain


def strand(*domains, reference=False):
    return SimpleNamespace(domains=list(domains), is_reference=reference)


def domain(helix, start, end, direction=Direction.FORWARD):
    if direction == Direction.REVERSE:
        start, end = end, start
    return Domain(helix_id=helix, start_bp=start, end_bp=end, direction=direction)


def test_components_preserve_paths_complements_scope_and_reference_exclusion():
    design = SimpleNamespace(strands=[
        strand(domain('a', 0, 2), domain('b', 0, 1)),
        strand(domain('a', 0, 2, Direction.REVERSE)),
        strand(domain('b', 0, 1, Direction.REVERSE)),
        strand(domain('c', 0, 1)),
        strand(domain('c', 1, 1), domain('a', 0, 0), reference=True),
        strand(domain('outside', 0, 5)),
    ])
    count, membership = components(design, {'a', 'b', 'c'})
    expected = {(h, bp, dr): 0 for h, size in [('a', 3), ('b', 2)]
                for bp in range(size) for dr in ('FORWARD', 'REVERSE')}
    expected.update({('c', bp, 'FORWARD'): 1 for bp in range(2)})
    assert count == 2
    assert membership == expected
    assert components(SimpleNamespace(strands=[]), {'a'}) == (0, {})


def test_partition_is_independent_of_strand_order_and_keeps_disconnected_nicks():
    strands = [strand(domain('a', 0, 1)), strand(domain('a', 3, 4)),
               strand(domain('a', 3, 4, Direction.REVERSE))]
    expected = {('a', bp, 'FORWARD'): int(bp >= 3) for bp in (0, 1, 3, 4)}
    expected.update({('a', bp, 'REVERSE'): 1 for bp in (3, 4)})
    for order in (strands, strands[::-1]):
        assert components(SimpleNamespace(strands=order), {'a'}) == (2, expected)
