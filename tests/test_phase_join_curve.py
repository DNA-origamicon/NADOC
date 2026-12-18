"""Curved Phase-Aware Join through the editor command, Full preview and cold replay."""

import time

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.part_phase_join import replay
from backend.api.routes_cluster_join import apply, faces, preview
from backend.api.routes_revolute import RevoluteRequest, create_revolute
from backend.core.atomistic import build_atomistic_model
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import create_empty_part
from backend.core.phase_join import PhaseJoinRequest
from backend.core.phase_join_pairs import PairedLookup
from backend.core.topology_integrity import (
    domain_order_errors,
    occupancy_errors,
    junction_errors,
)
from scripts.agent_structure_guard import audit


@pytest.fixture
def session():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            yield
    finally:
        _skip_geometry.reset(token)


def source(width, angle, end="start"):
    state.load_design(create_empty_part("__e2e__curved rail", "SQUARE"))
    create_revolute(
        RevoluteRequest(cells=list(np.ndindex(width, width)), radius_nm=49.33)
    )
    d = editor.extrude_segment(
        [(r + 12, c) for r, c in np.ndindex(width, width)],
        240,
        0,
        ligate_adjacent=False,
        separate_fresh_extrusions=False,
    )
    host, stem = d.cluster_transforms
    d = editor.transform_cluster(
        host.id,
        rotation=Rotation.from_euler("xyz", [33, 17, -23], degrees=True).as_quat(),
        translation=[4, -9, 20],
        log=True,
    )
    return d, PhaseJoinRequest(
        method="phase_join",
        fixed_cluster_id=host.id,
        moving_cluster_id=stem.id,
        attachment_bp=464,
        side_face="column-",
        end_face=end,
        corner_depth=width // 2,
        intersection_angle_deg=angle,
        expected_design_id=d.id,
        expected_revision=state.revision(),
    )


def test_curve_replay_and_closure(session, monkeypatch):
    from backend.core import phase_join_curve

    phase_join_curve._donor.cache_clear()
    before, body = source(4, 35)
    catalog = faces()["clusters"][0]["phase_surface"]
    assert catalog["spans"] == [4, 4]
    assert catalog["stations"][-1] == 927
    original = PairedLookup.solve
    calls = []

    def observe(self, *args, **kwargs):
        calls.append(self.pose)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(PairedLookup, "solve", observe)
    t = time.perf_counter()
    motion = preview(body.model_copy(update={"drag_preview": True}))
    print("drag", time.perf_counter() - t)
    assert motion["valid"] and motion["cylinders"] and not motion["preview_token"]
    assert not calls
    t = time.perf_counter()
    result = preview(body)
    print("full", time.perf_counter() - t)
    assert result["valid"], result.get("errors")
    assert calls and result["native_preview"]
    assert before == state.get_or_404()
    cuts = result["cuts"]
    assert len(cuts) == 16
    assert len({round(c["relative_curvature_nm_inv"], 6) for c in cuts}) == 2
    assert len({c["host_bp"] for c in cuts}) >= 4
    outer, inner = [
        next(c["angle_deg"] for c in cuts if c["side"] == 1 and c["layer"] == i)
        for i in (1, 0)
    ]
    assert outer < inner < 35
    assert inner + next(c["angle_deg"] for c in cuts if c["side"] == -1) < 180

    def no_search(*args, **kwargs):
        pytest.fail("Apply or replay performed another donor search")

    monkeypatch.setattr(PairedLookup, "solve", no_search)
    assert preview(body)["cuts"] == cuts
    assert phase_join_curve._donor.cache_info().hits >= 8
    monkeypatch.setattr(phase_join_curve, "_anchor", no_search)
    t = time.perf_counter()
    applied = apply(body.model_copy(update=dict(preview_token=result["preview_token"])))
    print("apply", time.perf_counter() - t)
    assert applied["join"]["cuts"] == cuts
    d = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert (
        d.cluster_transforms[0] == before.cluster_transforms[0]
        and d.deformations == before.deformations
    )
    assert not (domain_order_errors(d) + occupancy_errors(d) + junction_errors(d))
    params = d.feature_log[-1].params
    assert params["curved_join"] == 1
    assert len(params["transfers"]) == 8 and len(params["curve_anchors"]) == 4
    rebuilt, _ = replay(before, params)
    assert (
        rebuilt.cluster_transforms == d.cluster_transforms
        and rebuilt.helices == d.helices
    )
    assert audit(d)["status"] == "verified"
    with pytest.raises(ValueError, match="curved Join"):
        replay(before, params | {"curved_join": 0})


def test_curve_atomistic_end(session):
    before, body = source(2, 145, "end")
    from backend.api import phase_join_display

    result = preview(body)
    assert result["valid"], result.get("errors")
    token = _skip_geometry.set(False)
    try:
        applied = apply(
            body.model_copy(update=dict(preview_token=result["preview_token"]))
        )
    finally:
        _skip_geometry.reset(token)
    assert applied["helix_axes"] == result["native_preview"]["helix_axes"]
    assert (
        applied["nucleotides_compact"]
        == result["native_preview"]["nucleotides_compact"]
    )
    assert applied["straight_positions_by_helix"]
    assert phase_join_display.display(before, result["preview_token"]) is None
    assert (
        phase_join_display.display(state.get_or_404(), result["preview_token"])
        is not None
    )
    saved = state.get_or_404()
    atoms = {
        (a.helix_id, a.bp_index, a.direction, a.name): np.array([a.x, a.y, a.z])
        for a in build_atomistic_model(saved).atoms
        if a.name in ("O3'", "P")
    }
    lengths = [
        np.linalg.norm(atoms[(*a, "O3'")] - atoms[(*b, "P")])
        for a, b in backbone_continuation_edges(saved)
    ]
    assert len(lengths) == 8
    np.testing.assert_allclose(lengths, 0.1607, rtol=0, atol=1.0e-7)
    assert audit(saved)["status"] == "verified"


def test_curve_refusals(session):
    d, r = source(4, 35)
    for values in [
        dict(corner_depth=1),
        dict(azimuth_deg=20),
        dict(side_face="row-"),
        dict(attachment_bp=2),
        dict(attachment_bp=24, intersection_angle_deg=25),
        dict(intersection_angle_deg=6),
    ]:
        result = preview(r.model_copy(update=values))
        assert not result["valid"] and not result.get("preview_token"), values
        assert d == state.get_or_404()


def test_scoped_bend(session):
    d = editor.create_bundle(
        list(np.ndindex(2, 2)),
        321,
        lattice=LatticeType.SQUARE,
        name="__e2e__curved bend",
        ligate_adjacent=False,
    )
    host = d.cluster_transforms[0]
    d = editor.extrude_segment(
        [(12 + r, c) for r, c in np.ndindex(2, 2)],
        161,
        0,
        ligate_adjacent=False,
        separate_fresh_extrusions=False,
    )
    editor.add_cluster(
        "Rail", [h.id for h in d.helices if h.id not in host.helix_ids], log=True
    )
    d = editor.add_bend(
        40,
        280,
        curvature_deg_per_bp=0.25,
        direction_deg=90,
        affected_helix_ids=host.helix_ids,
    )
    stem = d.cluster_transforms[1]
    body = PhaseJoinRequest(
        method="phase_join",
        fixed_cluster_id=host.id,
        moving_cluster_id=stem.id,
        attachment_bp=160,
        side_face="row-",
        end_face="start",
        corner_depth=1,
        intersection_angle_deg=45,
        expected_design_id=d.id,
        expected_revision=state.revision(),
    )
    result = preview(body)
    assert result["valid"], result.get("errors")
    assert result["curved_bonds"]["min_nm"] == pytest.approx(0.1607)
    apply(body.model_copy(update=dict(preview_token=result["preview_token"])))
    assert audit(state.get_or_404())["status"] == "verified"


def test_shallow_departure(session):
    state.load_design(create_empty_part("__e2e__shallow rail", "SQUARE"))
    create_revolute(
        RevoluteRequest(cells=list(np.ndindex(4, 4)), radius_nm=320, degrees=30)
    )
    d = editor.extrude_segment(
        [(r + 12, c) for r, c in np.ndindex(4, 4)],
        240,
        0,
        ligate_adjacent=False,
        separate_fresh_extrusions=False,
    )
    host, stem = d.cluster_transforms
    body = PhaseJoinRequest(
        method="phase_join",
        fixed_cluster_id=host.id,
        moving_cluster_id=stem.id,
        attachment_bp=256,
        side_face="column-",
        end_face="start",
        corner_depth=2,
        intersection_angle_deg=15,
        shallow_departure=True,
        expected_design_id=d.id,
        expected_revision=state.revision(),
    )
    conventional = preview(body.model_copy(update=dict(shallow_departure=False)))
    assert conventional["valid"]
    result = preview(body)
    assert result["valid"], result.get("errors")
    cuts = result["cuts"]
    assert conventional["cuts"] != cuts
    reverse = preview(body.model_copy(update=dict(intersection_angle_deg=165)))
    assert reverse["valid"], reverse.get("errors")
    assert max(c["departure_deg"] for c in reverse["cuts"]) == pytest.approx(
        15, abs=0.3
    )
    assert result["curved_contacts"] == 0
    assert result["curved_bonds"]["count"] == 32
    assert len(cuts) == 16
    assert {d.find_helix(c["host_helix_id"]).grid_pos[1] for c in cuts} == {0, 1}
    for c in cuts:
        if c["side"] == 1:
            assert 5 <= c["departure_deg"] < 10
        elif c["layer"] == 1:
            assert c["departure_deg"] == pytest.approx(15, abs=0.3)
            assert c["angle_deg"] == pytest.approx(165, abs=0.3)
        else:
            assert 10 < c["departure_deg"] < 14
    apply(body.model_copy(update=dict(preview_token=result["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.feature_log[-1].params["shallow_departure"]
    from backend.core.deformation import deformed_frame_at_bp

    rail = next(c for c in saved.cluster_transforms if c.id == stem.id)
    axis = Rotation.from_quat(rail.rotation).apply([0, 0, 1])
    for cut in cuts:
        tangent = deformed_frame_at_bp(d, cut["host_bp"], cut["host_helix_id"])[
            "axis_dir"
        ]
        opening = np.degrees(np.arccos(abs(axis @ tangent)))
        assert opening == pytest.approx(cut["departure_deg"], abs=1e-6)
    assert audit(saved)["status"] == "verified"


def test_second_rail_preserves_both_rim_cuts(session):
    from backend.api import part_phase_join

    d, first = source(2, 35)
    packet = part_phase_join.preview(first, include_display=False)
    assert packet["valid"], packet["errors"]
    apply(first.model_copy(update=dict(preview_token=packet["preview_token"])))
    d = editor.extrude_segment(
        [(r + 22, c) for r, c in np.ndindex(2, 2)],
        240,
        0,
        ligate_adjacent=False,
        separate_fresh_extrusions=False,
    )
    assert faces()["clusters"][0]["phase_surface"]
    second = first.model_copy(
        update=dict(
            moving_cluster_id=d.cluster_transforms[-1].id,
            expected_revision=state.revision(),
        )
    )
    assert not preview(second)["valid"]
    assert state.get_or_404() == d
    second = second.model_copy(
        update=dict(attachment_bp=740, intersection_angle_deg=145)
    )
    packet = preview(second)
    assert packet["valid"], packet.get("errors")
    apply(second.model_copy(update=dict(preview_token=packet["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.cluster_transforms[:2] == d.cluster_transforms[:2]
    assert len(backbone_continuation_edges(saved)) == 16
    assert backbone_continuation_edges(d) < backbone_continuation_edges(saved)
    assert any(len(h.miter_lanes) == 4 for h in saved.helices)
    assert audit(saved)["status"] == "verified"


def test_joined_part_binary_geometry_matches_full(session, tmp_path, monkeypatch):
    from backend.api.crud import get_geometry
    from backend.core.design_geometry import (
        _compact_geometry_from_nucleotides, _geometry_for_design, _positions_for_design,
    )
    from backend.core.native_geometry_binary import unpack_geometry_binary

    monkeypatch.setenv("NADOC_DISPLAY_CACHE_DIR", str(tmp_path))
    _, body = source(4, 35)
    result = preview(body)
    apply(body.model_copy(update=dict(preview_token=result["preview_token"])))
    design = state.get_or_404()
    first = get_geometry(True, None, True, True, "ndgb1")
    packet = unpack_geometry_binary(first.body)
    full = _geometry_for_design(design)
    expected = _compact_geometry_from_nucleotides(full)
    for hid, directions in expected.items():
        for direction, bucket in directions.items():
            actual = packet["nucleotides_compact"][hid][direction]
            for key, column in bucket.items():
                assert actual[key] == column, (hid, direction, key)
    for record in full:
        if "helical_site" in record:
            b = packet["nucleotides_compact"][record["helix_id"]][record["direction"]]
            i = b["bp"].index(record["bp_index"])
            assert record["helical_site"] == dict(
                axis_point=b["ap"][i], radial_hat=b["rh"][i], azimuth_rad=b["az"][i],
                groove_offset_rad=b["go"][i], phase_roll_rad=b["roll"],
            )
    straight = design.model_copy(update={"deformations": [], "cluster_transforms": []})
    positions, axes = _positions_for_design(straight)
    assert packet["straight_positions_by_helix"] == positions
    assert packet["straight_helix_axes"] == axes
    again = get_geometry(True, None, True, False, "ndgb1")
    assert again.headers["X-NADOC-Display-Cache"] == "hit"
    assert again.body == first.body
    state.load_design(straight)
    assert get_geometry(True, None, True, False, "ndgb1").body != first.body
