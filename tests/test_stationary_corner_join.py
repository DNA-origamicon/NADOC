"""A seam between pre-positioned rails must never move the wheel."""
from types import SimpleNamespace

import pytest

from backend.core import cluster_join_free as free, join_corner


def request_and_scope(**changes):
    # Scope predicates only. No molecular geometry or part is authored here.
    moving = SimpleNamespace(id='arm', helix_ids=['a'])
    fixed = SimpleNamespace(id='second', helix_ids=['b'])
    strand = SimpleNamespace(id='s', is_scaffold=True,
                             domains=[SimpleNamespace(helix_id=h) for h in ['a', 'rim']])
    scope = SimpleNamespace(id='scope', cluster_transforms=[moving, fixed],
                            strands=[strand], scaffolds=lambda: [strand], feature_log=[], cluster_join_constraints=[],
                            overhangs=[], extensions=[], cluster_joints=[])
    params = dict(expected_design_id=scope.id, expected_revision=1, method='corner',
                  moving_cluster_id=moving.id, fixed_cluster_id=fixed.id,
                  max_trim_bp=0, max_extend_bp=0)
    return scope, free.FreeClusterJoinRequest(**(params | changes))


@pytest.mark.parametrize('changes', [
    {'world_translation': (0, .001, 0)}, {'world_rotation': (0, 0, 1, 0)},
    {'max_trim_bp': 1}, {'max_extend_bp': 1}, {'fixed_cluster_id': None},
    {'method': 'flexible'}, {'method': 'end_to_end'},
])
def test_external_route_prevents_motion_or_terminal_edits(monkeypatch, changes):
    monkeypatch.setattr(free, '_scope_reason', lambda *_: None)
    scope, body = request_and_scope(**changes)
    with pytest.raises(ValueError, match='connected outside'):
        free.propose_free_cluster_join(scope, body)


def test_stationary_corner_checks_both_faces_without_reposing(monkeypatch):
    monkeypatch.setattr(free, '_scope_reason', lambda *_: None)
    scope, body = request_and_scope()

    def check(source, posed, command, **kwargs):
        assert source is posed is scope
        assert command.fixed_cluster_id == 'second'
        return 'checked'

    monkeypatch.setattr(join_corner, 'propose_corner_join', check)
    assert free.propose_free_cluster_join(scope, body) == 'checked'
    scope.overhangs.append(SimpleNamespace(helix_id='a'))
    with pytest.raises(ValueError, match='Overhang'):
        free.propose_free_cluster_join(scope, body)
