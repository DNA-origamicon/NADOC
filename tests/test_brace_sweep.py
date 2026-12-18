"""Swept braces use the real two-ended command, including save/replay."""

import numpy as np
import pytest
from backend.api import state
from backend.api.routes_cluster_join import preview, apply
from backend.core.models import Design
from backend.core.sweep_path import sweep_frames
from scripts.agent_structure_guard import audit
from tests.test_brace import session, request, source  # noqa: F401


pytestmark = pytest.mark.usefixtures("session")


@pytest.mark.parametrize("kind", ["H", "A"])
def test_sweep(kind):
    d = source(kind)
    body = request(d, kind)
    straight = preview(body)
    assert straight["valid"], straight["errors"]
    chord = straight["sweep_frame"]["chord_nm"]
    body = body.model_validate(
        dict(
            body.model_dump(),
            sweep_path=[dict(xyz=[0, 3, chord / 2], angles=[0, 0, 10])],
        )
    )
    p = preview(body)
    assert p["valid"], p["errors"]
    assert straight["moving_transform"] == p["moving_transform"]
    assert p["stock_bp"] > straight["stock_bp"]
    assert p["sweep_frame"]["chord_nm"] == chord
    apply(body.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    op = saved.deformations[-1]
    assert saved.feature_log[-1].params["solution"]["sweep"] == op.model_dump(
        mode="json"
    )
    check_join_distances(saved, op)
    a, b = op.plane_a_bp, op.plane_b_bp
    xyz, r, _ = sweep_frames(
        op, [a - 1, a, b, b + 1], 0, None, np.array([0.0, 0.0, 1.0])
    )
    from backend.core.phase_miter import RISE

    np.testing.assert_allclose(
        xyz - xyz[1],
        [[0, 0, -RISE], [0, 0, 0], [0, 0, chord], [0, 0, chord + RISE]],
        atol=1e-8,
    )
    np.testing.assert_allclose(r, np.tile(np.eye(3), (4, 1, 1)), atol=1e-8)
    assert audit(saved)["status"] == "verified"


def test_crossing():
    from tests.test_brace_hosts import request as sites, add
    from backend.api import headless_build as editor
    from backend.api.routes_corner import ApplyMiter, apply_phase_miter
    from backend.core.models import LatticeType

    initial = editor.create_bundle(
        list(np.ndindex(4, 4)),
        641,
        lattice=LatticeType.SQUARE,
        name="__e2e__swept_crossing",
        ligate_adjacent=False,
    )
    apply_phase_miter(
        ApplyMiter(
            expected_design_id=initial.id,
            expected_revision=state.revision(),
            cluster_id=initial.cluster_transforms[0].id,
            position_bp=320,
            angle_deg=90,
            direction_deg=0,
            assignment="TT",
        )
    )
    d = state.get_or_404()
    faces = ["row+", "row+"]
    d = add(sites(d, [200, 560], faces))
    body = sites(d, [80, 440], faces)
    straight = preview(body)
    assert straight["valid"], straight["errors"]
    frame = straight["sweep_frame"]

    def bent(h):
        xyz = (np.array(frame["point_rotation"])[0] * h).tolist()
        xyz[2] = frame["chord_nm"] * 0.7
        return body.model_validate(dict(body.model_dump(), sweep_path=[dict(xyz=xyz)]))

    assert "overlap" in str(preview(bent(0))["errors"])
    saved = add(bent(7))
    assert audit(saved)["status"] == "verified"


def test_honeycomb_swept_then_straight():
    from backend.core.models import LatticeType
    from tests.test_brace_hosts import request as sites, add

    d = source("H", size=2, lattice=LatticeType.HONEYCOMB)
    faces = ["hc-6", "hc-0"]
    body = sites(d, [48, 48], faces)
    packet = preview(body)
    assert packet["valid"], packet["errors"]
    z = packet["sweep_frame"]["chord_nm"] / 2
    body = body.model_validate(
        dict(
            body.model_dump(),
            sweep_path=[dict(xyz=[1, 1, z * 0.6]), dict(xyz=[1, 1, z * 1.4])],
        )
    )
    saved = add(body)
    after = add(sites(saved, [112, 112], faces))
    assert after.deformations == saved.deformations
    assert audit(after)["status"] == "verified"


def check_join_distances(saved, op):
    from backend.core.atomistic import build_atomistic_model
    from backend.core.backbone_continuations import backbone_continuation_edges

    atoms = {
        (a.helix_id, a.bp_index, a.direction, a.name): np.array([a.x, a.y, a.z])
        for a in build_atomistic_model(saved).atoms
        if a.name in ("O3'", "P")
    }
    ids = set(op.affected_helix_ids)
    lengths = [
        np.linalg.norm(atoms[(*a, "O3'")] - atoms[(*b, "P")])
        for a, b in backbone_continuation_edges(saved)
        if (a[0] in ids) != (b[0] in ids)
    ]
    assert lengths and max(abs(v - 0.1607) for v in lengths) < 0.01, (
        min(lengths),
        max(lengths),
    )


@pytest.mark.parametrize("kind", ["H", "A"])
def test_fixed_auto_sweep(kind, monkeypatch):
    from scipy.spatial.transform import Rotation
    from backend.api import headless_build as editor
    from backend.core.phase_miter import RISE

    d = source(kind, size=2)
    if kind == "H":
        d = editor.transform_cluster(
            d.cluster_transforms[1].id,
            pivot=[1.125, 45, 26.72],
            translation=[4, 0, 6],
            rotation=Rotation.from_euler("xyz", [12, 23, -9], degrees=True).as_quat(),
            log=True,
        )
    body = request(d, kind, size=2).model_copy(update={"keep_clusters_fixed": True})
    m = preview(body.model_copy(update={"drag_preview": True}))
    assert m["valid"], m.get("errors")
    assert sum(c[0] for c in m["cylinders"]) > 4
    p = preview(body)
    assert p["valid"], p["errors"]
    assert p["moving_transform"] is None and state.get_or_404() == d
    frame = p["sweep_frame"]
    assert frame["arc_nm"] > frame["chord_nm"]
    assert np.linalg.norm(frame["endpoint_nm"][:2]) > 1
    assert not np.allclose(frame["end_rotation"], np.eye(3))

    def no_search(*args, **kwargs):
        pytest.fail("Replay must use recorded ends")

    monkeypatch.setattr("backend.core.brace._options", no_search)
    monkeypatch.setattr("backend.api.part_brace.search", no_search)
    apply(body.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.cluster_transforms[:-1] == d.cluster_transforms
    assert saved.feature_log[-1].params["keep_clusters_fixed"]
    op = saved.deformations[-1]
    assert len(op.params.points_nm) == 2
    b = op.plane_b_bp
    xyz, r, _ = sweep_frames(op, [b, b + 1], 0, None, np.array([0.0, 0.0, 1.0]))
    np.testing.assert_allclose(r[1], frame["end_rotation"], atol=1e-8)
    np.testing.assert_allclose(xyz[1] - xyz[0], r[1, :, 2] * RISE, atol=1e-8)
    check_join_distances(saved, op)
    assert audit(saved)["status"] == "verified"


def test_fixed_sweep_retries_an_incompatible_pair_and_checks_preview_token(monkeypatch):
    from backend.api import part_brace
    from fastapi import HTTPException

    d = source("H", size=2)
    body = request(d, "H", size=2)
    body.keep_clusters_fixed = True
    body.sites[0].attachment_bp = 48
    body.sites[1].attachment_bp = 112
    original = part_brace.search
    attempts = []

    def reject_first(local, req, key, plan, **kw):
        attempts.append((req.end_face, req.quarter_turns))
        if len(attempts) == 1:
            raise ValueError("Unavailable first register")
        return original(local, req, key, plan, **kw)

    monkeypatch.setattr(part_brace, "search", reject_first)
    result = preview(body)
    assert result["valid"], result["errors"]
    assert len(attempts) >= 3
    token = result["preview_token"]
    with pytest.raises(HTTPException) as exc:
        apply(
            body.model_copy(
                update={"keep_clusters_fixed": False, "preview_token": token}
            )
        )
    assert exc.value.status_code == 409
    assert state.get_or_404() == d
    apply(body.model_copy(update={"preview_token": token}))
    assert audit(state.get_or_404())["status"] == "verified"


def test_fixed_honeycomb_manual_edit():
    from backend.core.models import LatticeType
    from tests.test_brace_hosts import request as sites, add

    d = source("H", size=2, lattice=LatticeType.HONEYCOMB)
    body = sites(d, [64, 96], ["hc-6", "hc-0"])
    body.keep_clusters_fixed = True
    packet = preview(body)
    assert packet["valid"], packet["errors"]
    frame = packet["sweep_frame"]
    point = np.array(frame["endpoint_nm"]) / 2 + [2, 0, 0]
    edited = body.model_validate(
        dict(
            body.model_dump(), sweep_path=[dict(xyz=point.tolist(), angles=[0, 0, 10])]
        )
    )
    saved = add(edited)
    op = saved.deformations[-1]
    np.testing.assert_allclose(op.params.points_nm[-1], frame["endpoint_nm"])
    assert saved.cluster_transforms[:-1] == d.cluster_transforms
    check_join_distances(saved, op)
    assert audit(saved)["status"] == "verified"


def test_fixed_sweep_history_lifecycle():
    from backend.api import headless_build as editor, routes_cluster_join as join
    from backend.api.crud import delete_feature, revert_to_before_feature

    def reopen():
        saved = Design.model_validate_json(state.get_or_404().model_dump_json())
        assert audit(saved)["status"] == "verified"
        state.load_design(saved.model_copy(deep=True))
        return saved

    def check_restored(actual, expected):
        assert actual.feature_log == expected.feature_log
        assert actual.deformations == expected.deformations
        assert actual.cluster_transforms == expected.cluster_transforms
        assert actual.helices == expected.helices
        assert actual.strands == expected.strands
        assert actual.crossovers == expected.crossovers

    original = source("H", size=2).model_copy(deep=True)
    idx = len(original.feature_log)
    body = request(original, "H", size=2)
    body.keep_clusters_fixed = True
    body.sites[0].attachment_bp = 48
    body.sites[1].attachment_bp = 112
    packet = preview(body)
    assert packet["valid"], packet["errors"]
    apply(body.model_copy(update={"preview_token": packet["preview_token"]}))
    automatic = state.get_or_404().model_copy(deep=True)
    check_restored(state.undo()[0], original)
    check_restored(state.redo()[0], automatic)

    # A later independent operation distinguishes deletion from rollback.
    editor.rename_cluster(original.cluster_transforms[0].id, "Later")
    before = reopen()
    row = before.feature_log[idx]
    ctx = join.edit_context(row.id)
    assert ctx["inputs"]["keep_clusters_fixed"]
    point = np.array(packet["sweep_frame"]["endpoint_nm"]) / 2 + [2, 0, 0]
    edit = body.model_validate(
        dict(
            ctx["inputs"],
            expected_design_id=ctx["design_id"],
            expected_revision=ctx["revision"],
            sweep_path=[dict(xyz=point.tolist(), angles=[0, 0, 10])],
        )
    )
    p = join.edit_preview(row.id, edit)
    assert p["valid"], p["errors"]
    join.edit_apply(
        row.id, edit.model_copy(update={"preview_token": p["preview_token"]})
    )
    edited = state.get_or_404()
    assert [e.id for e in edited.feature_log] == [e.id for e in before.feature_log]
    assert edited.cluster_transforms[:-1] == before.cluster_transforms[:-1]
    assert len(edited.deformations) == 1
    op = edited.deformations[0]
    assert op.id == automatic.deformations[0].id
    assert len(op.params.points_nm) == 3
    assert edited.feature_log[idx].params["solution"]["sweep"] == op.model_dump(
        mode="json"
    )
    check_join_distances(edited, op)
    check_restored(state.undo()[0], before)
    check_restored(state.redo()[0], edited)
    saved = reopen()
    assert (
        join.edit_context(row.id)["inputs"]["sweep_path"]
        == edited.feature_log[idx].params["sweep_path"]
    )

    for remove in (revert_to_before_feature, delete_feature):
        remove(idx)
        removed = state.get_or_404()
        assert removed.deformations == original.deformations
        assert removed.helices == original.helices
        assert removed.strands == original.strands
        assert removed.crossovers == original.crossovers
        if remove is delete_feature:
            assert removed.cluster_transforms == before.cluster_transforms[:-1]
            assert [e.id for e in removed.feature_log] == [
                e.id for e in saved.feature_log if e.id != row.id
            ]
        else:
            check_restored(removed, original)
        assert (
            audit(Design.model_validate_json(removed.model_dump_json()))["status"]
            == "verified"
        )
        check_restored(state.undo()[0], saved)
        check_restored(state.redo()[0], removed)
        check_restored(state.undo()[0], saved)
