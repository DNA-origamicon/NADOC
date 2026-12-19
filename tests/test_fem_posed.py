"""Regression checks against the published, unmodified swept needle."""

from pathlib import Path

import numpy as np
import pytest

from backend.core.models import Design
from backend.core.deformation import deformed_nucleotide_arrays
from backend.physics import fem_solver as fem
from backend.physics.fem_thermal_reconstruction import ThermalReconstruction
from backend.physics.fem_posed import default_prestress, relative_spring_block


@pytest.fixture(scope="module")
def needle():
    path = (
        Path(__file__).resolve().parents[1]
        / "workspace/Shared Designs/Torque Needle/Torque needle - swept spokes.nadoc"
    )
    return Design.model_validate_json(path.read_bytes())


def test_needle_mesh_is_connected_and_keeps_placed_sites(needle):
    m = fem.build_fem_mesh(needle)
    assert fem._mesh_component_labels(m)[0] == 1
    assert len(m.springs) == 12
    assert not default_prestress(needle)
    a = {h.id: deformed_nucleotide_arrays(h, needle) for h in needle.helices}
    axes = {
        (h, b): x
        for h, q in a.items()
        for b, x in zip(q["bp_indices"], q["axis_points"])
    }
    assert len(m.nodes) == 15026
    np.testing.assert_allclose(
        [n.position for n in m.nodes],
        [axes[n.helix_id, n.global_bp] for n in m.nodes],
        atol=1e-10,
    )
    seams = joins = 0
    for e in m.elements:
        left, right = m.nodes[e.node_i], m.nodes[e.node_j]
        if left.helix_id != right.helix_id:
            joins += 1
        elif abs(left.global_bp - right.global_bp) > 1:
            assert {left.global_bp, right.global_bp} == {0, 575}
            seams += 1
    assert (joins, seams) == (92, 6)
    zero = np.zeros(6 * len(m.nodes))
    ref, axis = fem.deformed_positions_with_axis(needle, m, zero)
    np.testing.assert_allclose([p["position"] for p in axis], m.posed.axis, atol=1e-10)
    np.testing.assert_allclose(
        [p["backbone_position"] for p in ref], m.posed.target, atol=1e-10
    )
    thermal = ThermalReconstruction(needle, m, ref)
    u = np.random.default_rng(3).normal(0, 0.01, len(zero))
    positions, _ = fem.deformed_positions_with_axis(needle, m, u)
    xyz, normals = thermal.coordinates(u, with_normals=True)
    np.testing.assert_allclose(
        xyz, [p["backbone_position"] for p in positions], atol=1e-10
    )
    np.testing.assert_allclose(
        normals, [[p[k] for k in ("nx", "ny", "nz")] for p in positions], atol=1e-10
    )


def test_response_keeps_shaft_fixed(needle):
    anchor = [{"kind": "cluster", "id": needle.cluster_transforms[5].id}]

    def run(force):
        result = fem.predict_shape(
            needle,
            anchors=anchor,
            nonlinear=False,
            with_rmsf=False,
            field={"field_pN": force, "dir": [0, 1, 0]},
        )
        assert not result["use_prestress"]
        keys = set(map(tuple, result["anchor_keys"]))
        assert keys
        mask = np.array(
            [(p["helix_id"], p["bp_index"]) in keys for p in result["axis"]]
        )
        return np.array([p["position"] for p in result["axis"]]), mask

    rest, held = run(0)
    loaded, _ = run(1e-9)
    np.testing.assert_array_equal(rest[held], loaded[held])
    assert (loaded - rest)[rest[:, 0] > 249, 1].mean() > 0


def test_insert_spring_permits_rigid_rotation():
    offset = np.array([1.0, 2.0, -3.0])
    theta = np.array([0.2, 0.1, -0.05])
    motion = np.r_[np.zeros(3), theta, np.cross(theta, offset), theta]
    block = relative_spring_block(offset, 3.0)
    np.testing.assert_allclose(block @ motion, 0, atol=1e-12)
    assert block[0, 0] > 0
