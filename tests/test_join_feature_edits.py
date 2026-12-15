"""Real Join authoring, replacement, undo and feature history reconstruction."""

import numpy as np
import pytest
from fastapi import HTTPException
from backend.api import headless_build as editor, state
from backend.api import routes_cluster_join as join
from backend.api.crud import delete_feature, revert_to_before_feature
from backend.core.models import LatticeType, Design
from backend.core.cluster_join import ClusterJoinRequest
from tests.test_phase_join import make_inputs, settings
from tests.test_phase_join_honeycomb import honeycomb as honeycomb


def site_request(source):
    sites = join.candidates()["sites"]

    def port(cluster, kind):
        p = next(
            p for p in sites if p["cluster_id"] == cluster.id and p["kind"] == kind
        )
        return dict(cluster_id=cluster.id, port_id=p["id"])

    a, b = source.cluster_transforms
    return ClusterJoinRequest(
        first=port(a, "side"),
        second=port(b, "end"),
        gap_nm=2,
        expected_design_id=source.id,
        expected_revision=state.revision(),
    )


@pytest.mark.parametrize("phase", [True, False])
def test_join_feature_lifecycle(phase):
    with editor.scratch_session(LatticeType.SQUARE):
        cells = list(np.ndindex(4, 4))
        src = make_inputs(cells, cells)
        original = src.model_dump_json()
        idx = len(src.feature_log)
        body = settings(src, corner_depth=2) if phase else site_request(src)
        p = join.preview(body)
        assert p["valid"], p.get("errors")
        join.apply(body.model_copy(update={"preview_token": p["preview_token"]}))
        # Editing must not depend on any unsaved preview or undo-stack objects.
        state.load_design(
            Design.model_validate_json(state.get_or_404().model_dump_json())
        )
        before = state.get_or_404().model_dump_json()
        row = state.get_or_404().feature_log[-1]
        ctx = join.edit_context(row.id)
        assert ctx["revision"] == state.revision()
        assert ctx["inputs"]["method"] == body.method
        changes = dict(corner_depth=1, attachment_bp=65) if phase else dict(gap_nm=2.1)
        edit = body.model_copy(
            update={**changes, "expected_revision": state.revision()}
        )
        r = join.edit_preview(row.id, edit)
        assert r["valid"], r.get("errors")
        assert state.get_or_404().model_dump_json() == before
        request = edit.model_copy(update={"preview_token": r["preview_token"]})
        with pytest.raises(HTTPException):
            join.edit_apply(
                row.id,
                body.model_copy(
                    update={
                        "preview_token": r["preview_token"],
                        "expected_revision": state.revision(),
                    }
                ),
            )
        reply = join.edit_apply(row.id, request)
        after = Design.model_validate_json(state.get_or_404().model_dump_json())
        changed = after.feature_log[-1]
        assert changed.id == row.id and len(after.feature_log) == idx + 1
        assert all(changed.params[k] == v for k, v in changes.items())
        assert (
            changed.params["bridge_identity_seed"] == row.params["bridge_identity_seed"]
        )
        assert (
            reply["nucleotides_compact"] == r["native_preview"]["nucleotides_compact"]
        )
        with pytest.raises(HTTPException):
            join.edit_apply(row.id, request)
        from backend.api.part_history_navigation import replay_prefix

        rebuilt = replay_prefix(after, after.feature_log)
        assert rebuilt.strands == after.strands and rebuilt.helices == after.helices
        state.load_design(after)
        for remove in (revert_to_before_feature, delete_feature):
            remove(idx)
            prior = state.get_or_404()
            orig = Design.model_validate_json(original)
            assert prior.helices == orig.helices and prior.strands == orig.strands
            assert prior.cluster_transforms == orig.cluster_transforms
            assert len(prior.feature_log) == idx
            state.undo()
            assert state.get_or_404().feature_log[-1].id == row.id


def test_free_join_edit_replays_following_cluster_rename():
    from scipy.spatial.transform import Rotation
    from backend.core.cluster_join_free import FreeClusterJoinRequest

    with editor.scratch_session(LatticeType.SQUARE):
        cells = list(np.ndindex(4, 4))
        src = make_inputs(cells, cells)
        pose = join.preview(site_request(src))
        delta = np.array(pose["donor_world_delta"]).reshape(4, 4, order="F")
        stem = src.cluster_transforms[1].id
        body = FreeClusterJoinRequest(
            moving_cluster_id=stem,
            world_translation=delta[:3, 3].tolist(),
            world_rotation=Rotation.from_matrix(delta[:3, :3]).as_quat().tolist(),
            reach_nm=6,
            expected_design_id=src.id,
            expected_revision=state.revision(),
        )
        preview = join.preview(body)
        assert preview["valid"], preview.get("errors")
        join.apply(body.model_copy(update={"preview_token": preview["preview_token"]}))
        row = state.get_or_404().feature_log[-1]
        following = editor.rename_cluster(stem, "Branch").feature_log[-1]
        assert following.id != row.id
        ctx = join.edit_context(row.id)
        assert ctx["inputs"]["world_translation"] == list(body.world_translation)
        edit = body.model_copy(
            update={"expected_revision": state.revision(), "reach_nm": 5.9}
        )
        updated = join.edit_preview(row.id, edit)
        assert updated["valid"], updated.get("errors")
        join.edit_apply(
            row.id, edit.model_copy(update={"preview_token": updated["preview_token"]})
        )
        result = state.get_or_404()
        assert [entry.id for entry in result.feature_log[-2:]] == [row.id, following.id]
        assert result.feature_log[-2].params["reach_nm"] == 5.9
        assert (
            next(c.name for c in result.cluster_transforms if c.id == stem) == "Branch"
        )


def test_edit_honeycomb_oblique_join_switches_end_and_removes_residual(honeycomb):
    body = settings(
        honeycomb, side_face="hc-6", corner_depth=1.5, intersection_angle_deg=105.38
    )
    preview = join.preview(body)
    assert preview["valid"], preview.get("errors")
    join.apply(body.model_copy(update={"preview_token": preview["preview_token"]}))
    row = state.get_or_404().feature_log[-1]
    assert join.edit_context(row.id)["inputs"]["corner_depth"] == 1.5
    edit = settings(
        honeycomb,
        side_face="hc-6",
        corner_depth=2,
        end_face="end",
        intersection_angle_deg=74.625,
    )
    motion = join.edit_preview(row.id, edit.model_copy(update={"drag_preview": True}))
    assert motion["valid"] and motion["provisional"] and not motion["preview_token"]
    changed = join.edit_preview(row.id, edit)
    assert changed["valid"], changed.get("errors")
    join.edit_apply(
        row.id, edit.model_copy(update={"preview_token": changed["preview_token"]})
    )
    feature = state.get_or_404().feature_log[-1]
    assert feature.id == row.id and feature.params["end_face"] == "end"
    assert "staple_rotations" not in feature.params
    assert "74.625°" in feature.label
