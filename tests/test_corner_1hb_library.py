"""The phase index must not confuse duplex arm order with strand polarity."""
import pytest

from backend.core.corner_topology import corner_output_id
from experiments.corner_1hb_library import Key, domain, retained_key


def test_domain_is_exhaustive_and_directions_are_distinct():
    keys = list(domain())
    assert len(keys) == len(set(keys)) == 73250
    assert Key('hc', 20, 0, 150, 'REVERSE') in keys
    assert Key('square', 31, 31, 30, 'FORWARD') in keys
    with pytest.raises(ValueError):
        Key('hc', 21, 0, 80, 'FORWARD')
    with pytest.raises(ValueError):
        Key('square', 0.5, 0, 80, 'FORWARD')


@pytest.mark.parametrize('polarity', ['FORWARD', 'REVERSE'])
@pytest.mark.parametrize('reverse_pair', [False, True])
def test_retained_endpoints_follow_native_arm_identity(polarity, reverse_pair):
    outgoing = corner_output_id('test', 'outgoing-helix', 'original')
    d = dict(feature_log=[dict(op_kind='corner', params=dict(operation_id='test', angle_deg=80, direction_deg=240))],
             helices=[dict(id=outgoing, label='out', direction=polarity),
                      dict(id='original', label='in', direction=polarity)])
    labels, tips = ['out', 'in'], [129, 120]
    if reverse_pair:
        labels.reverse(); tips.reverse()
    source = dict(family='square', angle=80, direction=240,
                  phase_keys=dict(helix_labels=labels, tip_bps=tips, insert_counts=[2, 3]))
    key, detail = retained_key(d, source)
    assert key == Key('square', 24, 1, 80, polarity)
    assert detail['incoming_tip_bp'] == 120
    assert detail['outgoing_tip_bp'] == 129


def test_unknown_arm_ownership_is_not_guessed_from_bp_order():
    d = dict(feature_log=[dict(op_kind='corner', params=dict(operation_id='test', angle_deg=80, direction_deg=0))],
             helices=[dict(id='a', direction='FORWARD'), dict(id='b', direction='FORWARD')])
    source = dict(family='square', angle=80, direction=0,
                  phase_keys=dict(helix_labels=[0, 1], tip_bps=[120, 129], insert_counts=[2, 2]))
    with pytest.raises(ValueError, match='arm ownership'):
        retained_key(d, source)
