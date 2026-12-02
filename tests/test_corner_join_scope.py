"""Incremental Corner joins at a high-bp tip retain unrelated components."""
import uuid

import pytest

from backend.api.generated_history import GeneratedHistory
from backend.api.part_corner_join_commands import CornerJoinSettings, parameters, recorded_candidate
from backend.api.part_proof_commands import execute, dependencies
from backend.api.part_section_commands import compile_seed_params
from backend.core.cluster_join_corner import CornerJoinRequest, free_end, propose_corner_join
from backend.core.models import ClusterRigidTransform
from backend.core.part_history_contract import create_empty_part, assess_part_history


def high_tip_source():
    history = GeneratedHistory(create_empty_part('__e2e__high_tip_corner', 'SQUARE'), CornerJoinSettings())
    def step(kind, params):
        params = {'_proof_version': 1, **params}
        before = history.design
        after = execute(kind, before, params)
        history.record(before, after, kind, kind, params, str(len(before.feature_log)), scoped=False)
    groups = []
    for index, name in enumerate(('Host', 'High-tip donor', 'Unrelated')):
        prior = {h.id for h in history.design.helices}
        step('independent-section-seed', compile_seed_params(
            {'cells': [[0, 0]], 'length_bp': 32}, index, uuid.uuid4()))
        hid = next(h.id for h in history.design.helices if h.id not in prior)
        c = ClusterRigidTransform(name=name, helix_ids=[hid])
        step('cluster_create', {'cluster': c.model_dump(mode='json'), '_proof_version': 3})
        groups.append((c.id, hid))
    step('cluster_op', {'cluster_id': groups[1][0], 'translation': [-10.454, 0, 0],
                       'rotation': [0, 2**-.5, 0, 2**-.5], 'pivot': [0, 0, 0]})
    step('cluster_op', {'cluster_id': groups[2][0], 'translation': [30, 0, 0],
                       'rotation': [0, 0, 0, 1], 'pivot': [0, 0, 0]})
    host, donor = groups[0][1], groups[1][1]
    for a, b in [((donor, 31, 'FORWARD'), (host, 0, 'FORWARD')),
                 ((host, 0, 'REVERSE'), (donor, 31, 'REVERSE'))]:
        step('forced-ligation-create', {'_fl_id': str(uuid.uuid4()),
            'three_prime_strand_id': free_end(history.design, a, '3p').id,
            'five_prime_strand_id': free_end(history.design, b, '5p').id})
    return history.design, groups


def test_high_tip_incremental_join_and_replay():
    source, groups = high_tip_source()
    body = CornerJoinRequest(method='corner', fixed_cluster_id=groups[0][0],
        moving_cluster_id=groups[1][0], expected_design_id=source.id, expected_revision=0)
    with pytest.raises(ValueError, match='low-bp'):
        propose_corner_join(source, body.model_copy(update={'algorithm_version': 1}), identity_seed='legacy')
    legacy = parameters(body, 'legacy')
    legacy.pop('algorithm_version')
    with pytest.raises(ValueError, match='low-bp'):
        execute('cluster-join', source, legacy)
    result, report = propose_corner_join(source, body, identity_seed='high-tip')
    assert len(result.scaffolds()) == 2
    assert report['scaffold_count_after'] == 2
    assert report['cuts'][0]['shaft_bp'] < 31
    assert report['cuts'][0]['host_bp'] > 0
    unrelated = groups[2][1]
    before = [s for s in source.scaffolds() if any(d.helix_id == unrelated for d in s.domains)]
    after = [s for s in result.scaffolds() if any(d.helix_id == unrelated for d in s.domains)]
    assert before == after
    result = recorded_candidate(source, result, parameters(body, 'high-tip'))
    proof = assess_part_history(result, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof


def test_internal_tip_is_rejected_without_mutation():
    from backend.core.corner_join_scope import tip_direction
    with pytest.raises(ValueError, match='terminal'):
        tip_direction(16, range(32), [0, 0, 1])
    with pytest.raises(ValueError, match='unambiguous'):
        tip_direction(2, range(5), [0, 0, 1])
