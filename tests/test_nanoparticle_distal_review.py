"""The isolated proposal attains the reach bound without accepting collisions."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from experiments.nanoparticle_distal_review import (
    distal_move,
    source,
    candidate,
    measure,
)

pytestmark = [pytest.mark.slow, pytest.mark.headless]


@pytest.mark.parametrize("center", [[-4.0, 0.0, 0.0], [4.0, 3.0, 1.0], [0.0, 0.0, 7.0]])
def test_distal_rotation_reaches_triangle_inequality_bound(center):
    root, joint = np.array([1.0, 2.0, 3.0]), np.array([3.0, 4.0, 5.0])
    move = distal_move(root, joint, center)
    actual = joint + Rotation.from_quat(move["rotation"]).apply(
        np.asarray(center) - joint
    )
    assert np.linalg.norm(actual - root) == pytest.approx(
        np.linalg.norm(joint - root) + np.linalg.norm(np.asarray(center) - joint)
    )
    assert move["pivot"] == joint.tolist() and move["translation"] == [0.0, 0.0, 0.0]


def test_review_search_preserves_roots_and_replays_saved_commands():
    from backend.api.part_proof_commands import execute_long, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design

    base, current = source()
    original = base.model_dump_json(), current.model_dump_json()
    with pytest.raises(ValueError, match="collides"):
        candidate(current)
    result = candidate(current, base)
    before, after = measure(current), measure(result)
    assert after["anchor_distance_nm"] > before["anchor_distance_nm"] + 2
    assert after["anchor_distance_nm"] == pytest.approx(
        after["upper_bound_nm"], abs=1e-6
    )
    assert after["core_clearance_nm"] >= 0 and after["duplex_clearance_nm"] >= 0
    assert after["roots_nm"] == pytest.approx(before["roots_nm"], abs=1e-7)
    assert after["joint_error_nm"] < 0.02
    assert (base.model_dump_json(), current.model_dump_json()) == original
    reopened = Design.model_validate_json(result.model_dump_json())
    assert (
        assess_part_history(reopened, execute=execute_long, dependencies=dependencies)[
            "status"
        ]
        == "verified"
    )
    assert reopened.feature_log[-2].op_kind == "nanoparticle-patch"
    assert reopened.feature_log[-1].params["fixed_center"] is True
