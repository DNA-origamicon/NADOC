"""Full, atomistic and history checks for a phase-aware cut after deformation."""

import json
from uuid import uuid4

import numpy as np
import pytest
from fastapi import HTTPException
from scipy.spatial.transform import Rotation

from backend.api import crud, headless_build as editor, state
from backend.api import part_deformation_preview_sessions as sessions
from backend.api.routes_corner import (
    ApplyMiter,
    PreviewMiter,
    apply_phase_miter,
    edit_phase_miter,
    preview_phase_miter,
)
from backend.api.routes_deformation import AddDeformationBody, add_deformation
from backend.core.atomistic import build_atomistic_model
from backend.core.deformation import _frame_at_bp
from backend.core.design_bond_review import review_design_bonds
from backend.core.models import Design, LatticeType
from scripts.agent_structure_guard import audit
from tests.test_phase_miter import assert_miter_connections, source


def beam(lattice):
    return editor.create_bundle(
        list(np.ndindex(2, 2)), 161, lattice=lattice, ligate_adjacent=False
    )


def cut(*, bp=80, angle=90, direction=0, feature=None):
    request = PreviewMiter(
        **source(), position_bp=bp, angle_deg=angle, direction_deg=direction
    )
    before = state.get_or_404().model_dump_json()
    preview = json.loads(preview_phase_miter(request, feature).body)
    assert before == state.get_or_404().model_dump_json()
    body = ApplyMiter(
        **request.model_dump(),
        assignment=preview["assignment"],
        preview_token=preview["preview_token"],
    )
    response = edit_phase_miter(feature, body) if feature else apply_phase_miter(body)
    assert (
        json.loads(response.body)["nucleotides_compact"]
        == preview["candidate"]["nucleotides_compact"]
    )
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert audit(saved)["status"] == "verified"
    report = review_design_bonds(saved)
    assert report["geometry"]["complete"] and not report["geometry"]["long_all"]
    return saved, preview


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
@pytest.mark.parametrize("mode", ["before", "across", "after"])
def test_transport(lattice, mode):
    with editor.scratch_session(lattice):
        d = beam(lattice)
        start, end = {"before": (10, 50), "across": (10, 150), "after": (110, 150)}[
            mode
        ]
        cluster = d.cluster_transforms[0].id
        for kind, params in [
            ("bend", dict(curvature_deg_per_bp=0.15, direction_deg=32)),
            ("twist", dict(total_degrees=26)),
        ]:
            add_deformation(
                AddDeformationBody(
                    type=kind,
                    plane_a_bp=start,
                    plane_b_bp=end,
                    targets=[dict(kind="cluster", id=cluster)],
                    cluster_ids=[cluster],
                    params=dict(kind=kind, **params),
                )
            )
        original, _ = state.copy_for_persist()
        saved, preview = cut()
        assert ("rigid_span" in preview) == (mode == "across")
        assert len(saved.feature_log) == 4
        assert saved.feature_log[:-1] == original.feature_log
        assert [op.params for op in saved.deformations] == [
            op.params for op in original.deformations
        ]
        fixed, moving = (
            [h for h in saved.helices if h.phase_miter.moving == side]
            for side in (False, True)
        )
        q = Rotation.from_quat(saved.cluster_transforms[1].rotation).as_matrix()
        frame = np.asarray(preview["plane_pose"]["rotation"])
        np.testing.assert_allclose(
            q,
            frame @ Rotation.from_euler("x", -90, degrees=True).as_matrix() @ frame.T,
            atol=1e-10,
        )
        # Composition preserves each total rotation even across the rigid port.
        end_frame = _frame_at_bp(saved, 160 - min(h.bp_start for h in moving), moving)[
            1
        ]
        np.testing.assert_allclose(
            end_frame, _frame_at_bp(original, 160)[1], atol=1e-10
        )
        if mode != "across":
            np.testing.assert_allclose(
                _frame_at_bp(saved, 60, fixed)[0],
                _frame_at_bp(original, 60)[0],
                atol=1e-10,
            )
        assert_miter_connections(saved, build_atomistic_model(saved))


def test_edit_delete_and_refuse_reverse_order():
    with editor.scratch_session(LatticeType.SQUARE):
        beam(LatticeType.SQUARE)
        editor.add_twist(0, 160, degrees_per_nm=0.4)
        original, _ = state.copy_for_persist()
        saved, _ = cut()
        edited, _ = cut(feature=saved.feature_log[-1].id, bp=81, angle=75)
        assert [f.id for f in saved.feature_log] == [f.id for f in edited.feature_log]
        for kind, cluster in zip(
            ("bend", "twist"), edited.cluster_transforms, strict=True
        ):
            with pytest.raises(HTTPException, match="Separate the cluster"):
                sessions.prepare_create(
                    dict(
                        mode="create",
                        preview_id=str(uuid4()),
                        feature_id=str(uuid4()),
                        expected_design_id=edited.id,
                        expected_revision=state.revision(),
                        type=kind,
                        targets=[dict(kind="cluster", id=cluster.id)],
                        cluster_ids=[cluster.id],
                    )
                )
        with pytest.raises(HTTPException, match="Separate the cluster"):
            editor.add_bend(10, 30, curvature_deg_per_bp=0.5)
        assert state.get_or_404() == edited
        crud.delete_feature(len(edited.feature_log) - 1)
        restored = state.get_or_404()
        assert restored.deformations == original.deformations
        assert restored.helices == original.helices
        assert (
            audit(Design.model_validate_json(restored.model_dump_json()))["status"]
            == "verified"
        )


@pytest.mark.parametrize("partial", [True, False])
def test_invalid_deformation_scope_or_window_is_atomic(partial):
    with editor.scratch_session(LatticeType.SQUARE):
        d = beam(LatticeType.SQUARE)
        editor.add_twist(
            79,
            81,
            total_degrees=3,
            affected_helix_ids=[d.helices[0].id] if partial else [],
        )
        before = state.get_or_404().model_dump_json()
        with pytest.raises(
            HTTPException, match="entire cluster" if partial else "entire twist window"
        ):
            cut()
        assert state.get_or_404().model_dump_json() == before


@pytest.mark.parametrize("lattice", [LatticeType.SQUARE, LatticeType.HONEYCOMB])
def test_directed_turn_and_one_sided_overlap(lattice):
    with editor.scratch_session(lattice):
        beam(lattice)
        editor.add_twist(10, 80, total_degrees=25)
        editor.add_bend(80, 150, curvature_deg_per_bp=0.2)
        saved, preview = cut(angle=70, direction=90)
        assert preview["rigid_span"][0] < 80 < preview["rigid_span"][1]
        frame = np.asarray(preview["plane_pose"]["rotation"])
        np.testing.assert_allclose(
            frame, Rotation.from_euler("z", 25, degrees=True).as_matrix(), atol=1e-10
        )
        turn = Rotation.from_euler("y", -70, degrees=True).as_matrix()
        np.testing.assert_allclose(
            Rotation.from_quat(saved.cluster_transforms[1].rotation).as_matrix(),
            frame @ turn @ frame.T,
            atol=1e-10,
        )
        assert_miter_connections(saved, build_atomistic_model(saved))
