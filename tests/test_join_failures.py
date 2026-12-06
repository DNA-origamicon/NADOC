"""Construction failures are inspectable and cannot be retried as short links."""
import json
import numpy as np
import pytest

from backend.core.join_failures import JoinConstructionFailure


def test_offset_failure_accounts_for_candidates_and_reports_missing_support():
    from backend.core.join_corner_offsets import SolvedCornerOffsets
    selector = object.__new__(SolvedCornerOffsets)
    selector.groups = [((-1, 1), (9, 9), (), [], None),
                       ((-1, 1), (1, 1), (), [], None)]
    selector.digest = 'pinned-table'
    geo = {(h, bp, 'FORWARD'): (None, np.array([0., 0., bp]), np.array([0., 0., 1.]))
           for h in ('h', 's') for bp in (0, 20)}
    pair = dict(host='h', stem='s', side=-1, center=np.array([0., 0., 10.]))
    plan = dict(u=np.array([1., 0., 0.]), v=np.array([0., 0., 1.]), spans={'h': (0, 20), 's': (0, 20)})
    with pytest.raises(JoinConstructionFailure) as error:
        selector.select(pair, plan, geo, lambda *a: {}, 8)
    report = error.value.report()
    assert report['code'] == 'canonical-offset-candidates-exhausted'
    assert report['geometry_evaluated'] is False and report['retry_short_offsets'] is False
    assert report['details']['rejected_groups'] == {'insertion-limit': 1, 'host-plane-clearance': 1}
    assert report['details']['candidate_groups'] == 2
    assert report['details']['examples']['host-plane-clearance']['missing_support']
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize('independent,expected_calls', [(True, 1), (False, 9)])
def test_only_typed_offset_independent_failures_stop_retries(monkeypatch, independent, expected_calls):
    from backend.api import part_corner_join_commands as commands
    from backend.core.cluster_join_t import TCornerJoinRequest
    from backend.core.part_history_contract import create_empty_part
    design = create_empty_part('Failure ownership', 'SQUARE')
    monkeypatch.setattr(commands.state, 'copy_for_persist', lambda: (design, 4))
    calls = []
    def reject(*args, **kwargs):
        calls.append(1)
        if independent:
            raise JoinConstructionFailure('Unsupported angle', code='unsupported-intersection-angle', details={'supported_angles_deg': [90]})
        raise ValueError('Short connector does not fit')
    monkeypatch.setattr(commands, 'propose', reject)
    body = TCornerJoinRequest(method='corner_t', fixed_cluster_id='host', moving_cluster_id='stem',
                              expected_design_id=design.id, expected_revision=4)
    report = commands.preview_corner(body)
    assert not report['valid']
    assert len(calls) == expected_calls
    assert ('failure' in report) == independent
    if independent:
        assert report['failure']['details']['supported_angles_deg'] == [90]


@pytest.mark.parametrize('has_short,expected_calls', [(True, 9), (False, 1)])
def test_rejection_geometry_keeps_the_offset_actually_evaluated(monkeypatch, has_short, expected_calls):
    from backend.api import part_corner_join_commands as commands
    from backend.core.cluster_join_t import TCornerJoinRequest
    from backend.core.part_history_contract import create_empty_part
    from backend.core.models import ClusterRigidTransform
    design = create_empty_part('Rejection ownership', 'SQUARE')
    design.cluster_transforms = [ClusterRigidTransform(id='host', name='host', helix_ids=[]),
                                 ClusterRigidTransform(id='stem', name='stem', helix_ids=[])]
    monkeypatch.setattr(commands.state, 'copy_for_persist', lambda: (design, 4))
    calls = []
    def propose(source, body, **kwargs):
        calls.append(body.short_connection_offset_bp)
        if body.short_connection_offset_bp:
            raise ValueError('Short connector does not fit')
        bridges = [dict(id='connector', role='short' if has_short else 'corner')]
        return source, dict(bridges=bridges, valid=True, warnings=[])
    monkeypatch.setattr(commands, 'propose', propose)
    monkeypatch.setattr(commands, 'recorded_candidate', lambda source, candidate, params: candidate)
    checks = dict(join_clashes=1, ring_piercings=0, max_seam_bond_nm=.16, other_contacts=0)
    monkeypatch.setattr(commands, 'geometry_report', lambda *a, **kw: checks)
    body = TCornerJoinRequest(method='corner_t', fixed_cluster_id='host', moving_cluster_id='stem',
                              expected_design_id=design.id, expected_revision=4)
    report = commands.preview_corner(body)
    assert not report['valid']
    assert report['geometry'] == checks
    assert report['short_connection_offset_bp'] == 0
    assert len(calls) == expected_calls
