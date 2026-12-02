"""Bridge bounds constrain contour length without reducing required reach."""

import pytest

from backend.core.join_options import JoinBridgeOptions, flexible_bridge_length


def test_minimum_adds_slack_and_maximum_never_truncates_required_reach():
    assert flexible_bridge_length(.5) == 3
    assert flexible_bridge_length(.5, minimum=12) == 12
    assert flexible_bridge_length(4, minimum=3) > 3
    with pytest.raises(ValueError, match="maximum bridge length"):
        flexible_bridge_length(4, maximum=3)
    assert flexible_bridge_length(.5, minimum=6, maximum=6) == 6


@pytest.mark.parametrize('values', [
    dict(min_bridge_nt=9, max_bridge_nt=8), dict(min_bridge_nt=-1),
    dict(max_bridge_nt=65), dict(min_bridge_nt=3.5), dict(max_bridge_nt=True),
])
def test_invalid_bounds_fail_before_authoring(values):
    with pytest.raises(ValueError):
        JoinBridgeOptions(**values)
