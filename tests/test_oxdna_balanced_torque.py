from dataclasses import replace
import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from backend.core.oxdna_balanced_torque import couple_forces, engine_for
from backend.core.oxdna_torsion import TORQUE_UNIT, TorsionFixture, forces_text
from backend.core.oxdna_torsion_metrics import measure_frame
from backend.api.routes_oxdna import TorsionTest

POINTS = np.array([[2.0, 0, 0], [-1, 2, 0.2], [-2, -1, 0.6], [1, -2, -0.3]])


@pytest.mark.parametrize("angle", [0, 90, 170])
@pytest.mark.parametrize("torque", [-5, 0, 5])
def test_exact_vector_moment_and_zero_resultant_under_deformation(angle, torque):
    r = Rotation.from_euler("x", angle, degrees=True).apply(POINTS) * [1, 1.5, 0.8] + [
        50,
        -20,
        100,
    ]
    axis = np.array([1.0, 2, 3])
    axis /= np.linalg.norm(axis)
    f = couple_forces(r, axis, torque)
    np.testing.assert_allclose(f.sum(axis=0), 0, atol=1e-12)
    np.testing.assert_allclose(
        np.cross(r - [4, 2, 7], f).sum(axis=0), axis * torque, atol=1e-12
    )


def test_periodic_images_and_reference_translation_do_not_change_force():
    box = np.array([30.0, 30, 30])
    r = POINTS + [29, 15, 29]
    expected = couple_forces(r, [0, 0, 1], 7)
    np.testing.assert_allclose(
        couple_forces(r % box, [0, 0, 1], 7, box), expected, atol=1e-12
    )
    with pytest.raises(ValueError, match="collinear"):
        couple_forces([[0, 0, 0], [1, 0, 0], [2, 0, 0]], [0, 0, 1], 1)


def fixture():
    return TorsionFixture(
        mode="tangential",
        steps=100,
        target=5,
        clamp_stiffness=20,
        drive_stiffness=5,
        checkpoint_sha256="unused",
        axis=[0, 0, 1],
        center=[0, 0, 0],
        box=[30, 30, 30],
        clamp_indices=[],
        drive_indices=list(range(4)),
        clamp_positions=[],
        drive_positions=POINTS.tolist(),
        clamp_images=[],
        drive_images=np.zeros((4, 3)).tolist(),
        drive_forces=[],
        redistribute=True,
    )


def test_native_force_protocol_resume_and_metric_reconstruct_current_load():
    f = fixture()
    text = forces_text(f, 25, dict(start=5, end=-5, steps=100))
    assert "type = balanced_torque" in text and "type = string" not in text
    assert f"torque = {2.5 / TORQUE_UNIT:.16g}" in text
    assert f"rate = {-0.1 / TORQUE_UNIT:.16g}" in text
    frame = Rotation.from_euler("y", 65, degrees=True).apply(POINTS)
    m = measure_frame(f, 20, frame, command_value=-4)
    assert m["applied_torque_pn_nm"] == pytest.approx(-4)


def test_legacy_defaults_and_rotation_incompatibility():
    cfg = TorsionTest(mode="tangential", target=5)
    assert not cfg.redistribute and "redistribute" not in cfg.model_dump()
    with pytest.raises(ValueError, match="prescribed rotation"):
        TorsionTest(mode="rotation", target=5, redistribute=True)
    assert not replace(fixture(), redistribute=False).redistribute


def test_missing_controller_engine_fails_instead_of_falling_back(tmp_path, monkeypatch):
    monkeypatch.setenv("NADOC_OXDNA_TORQUE_BIN", str(tmp_path / "missing"))
    assert engine_for({}, "stock") == "stock"
    with pytest.raises(ValueError, match="native balanced-torque engine"):
        engine_for({"torsion": {"redistribute": True}}, "stock")


def test_torque_edit_preserves_existing_anchor_stiffness_before_alias_exists(
    tmp_path, monkeypatch
):
    from backend.api import routes_oxdna as routes
    from backend.core.oxdna_job import OxdnaJob, OxdnaStatus

    job = OxdnaJob(
        job_id="fixture",
        design_name="fixture",
        parent_job_id="parent",
        status=OxdnaStatus.queued,
        created_at=0,
        run_config={
            "kind": "run",
            "anchor_stiff": 20,
            "steps": 1000,
            "torsion": {"mode": "tangential", "target": 5},
        },
    )
    job.job_dir(tmp_path).mkdir(parents=True)
    monkeypatch.setattr(routes, "_workspace", lambda: tmp_path)

    class Captured(Exception):
        pass

    def prepare(parent, request, **kwargs):
        assert request.anchor_stiff == 20
        assert request.torsion.redistribute
        raise Captured()

    monkeypatch.setattr(routes, "_prepare_run_job", prepare)
    with pytest.raises(Captured):
        routes._rebuild_continuation_settings(
            job, {"torsion": {"mode": "tangential", "target": 5, "redistribute": True}}
        )
