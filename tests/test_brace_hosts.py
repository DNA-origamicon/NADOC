"""Native, detached Brace authoring with curved and reused hosts."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation
from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_cluster_join import preview, apply
from backend.api.routes_revolute import create_revolute, RevoluteRequest
from backend.core.brace import BraceRequest, brace_faces
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import create_empty_part
from backend.core.deformation import deformed_nucleotide_arrays
from scripts.agent_structure_guard import audit
from tests.test_brace import source


@pytest.fixture
def session():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            yield
    finally:
        _skip_geometry.reset(token)


def request(d, stations, faces, layers=(None, None)):
    return BraceRequest(
        method="brace",
        expected_design_id=d.id,
        expected_revision=state.revision(),
        cells=[list(x) for x in np.ndindex(2, 2)],
        sites=[
            dict(cluster_id=c.id, side_face=f, attachment_bp=i, lateral_layer=layer)
            for c, i, f, layer in zip(d.cluster_transforms, stations, faces, layers)
        ],
    )


def add(r):
    before = state.get_or_404()
    packet = preview(r)
    assert packet["valid"], packet["errors"]
    assert state.get_or_404() == before
    apply(r.model_copy(update=dict(preview_token=packet["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert backbone_continuation_edges(before) < backbone_continuation_edges(saved)
    return saved


@pytest.mark.parametrize("kind", ["A", "H"])
def test_second_cut_on_original_hosts(session, kind):
    d = source(kind)
    first, second, faces = (
        ([80, 240], [48, 272], ["row+", "row+"])
        if kind == "A"
        else ([48, 48], [112, 112], ["row+", "row-"])
    )
    d = add(request(d, first, faces))
    assert not preview(request(d, first, faces))["valid"]
    assert state.get_or_404() == d
    saved = add(request(d, second, faces))
    assert saved.cluster_transforms[:-1] == d.cluster_transforms
    assert any(len(h.miter_lanes) >= 4 for h in saved.helices)
    for old, new in zip(d.helices, saved.helices):
        assert new.miter_lanes[: len(old.miter_lanes)] == old.miter_lanes
    assert audit(saved)["status"] == "verified"


def ring_source(depth=2):
    state.load_design(create_empty_part("Brace ring", "SQUARE"))
    create_revolute(
        RevoluteRequest(
            cells=list(np.ndindex(depth, 2)), radius_nm=640 * 0.334 / (2 * np.pi)
        )
    )
    d = editor.extrude_segment(
        [(i + 11, j) for i, j in np.ndindex(2, 2)],
        161,
        0,
        ligate_adjacent=False,
        separate_fresh_extrusions=False,
    )

    def center(c):
        return np.mean(
            [
                deformed_nucleotide_arrays(d.find_helix(h), d)["axis_points"]
                for h in c.helix_ids
            ],
            axis=(0, 1),
        )

    ring, shaft = d.cluster_transforms
    origin = center(shaft)
    return editor.transform_cluster(
        shaft.id,
        pivot=origin,
        translation=center(ring) - origin,
        rotation=Rotation.from_euler("x", -90, degrees=True).as_quat(),
        log=True,
    )


def test_revolute_station(session):
    d = ring_source()
    host = brace_faces(d)["clusters"][0]
    assert host["brace_surface"]["stations"][-1] == 639
    r = request(d, [320, 80], ["column+", "column+"])
    drag = preview(r.model_copy(update={"drag_preview": True}))
    assert drag["valid"], drag.get("errors")
    assert len(drag["cylinders"]) > len(d.helices) + 4
    saved = add(r)
    assert saved.deformations == d.deformations
    assert saved.cluster_transforms[:-1] == d.cluster_transforms
    for a, b in zip(d.helices, saved.helices):
        np.testing.assert_allclose(
            deformed_nucleotide_arrays(a, d)["axis_points"],
            deformed_nucleotide_arrays(b, saved)["axis_points"],
            atol=1e-8,
        )
    assert audit(saved)["status"] == "verified"


def test_revolute_preview_reports_actual_bond_range(session):
    from backend.core.atomistic import build_atomistic_model

    d = ring_source()
    r = request(d, [320, 80], ["column+", "column+"])
    packet = preview(r)
    assert packet["valid"], packet["errors"]
    apply(r.model_copy(update=dict(preview_token=packet["preview_token"])))
    saved = state.get_or_404()
    atoms = {
        (a.helix_id, a.bp_index, a.direction, a.name): np.array([a.x, a.y, a.z])
        for a in build_atomistic_model(saved).atoms
        if a.name in ("O3'", "P")
    }
    ids = set(d.cluster_transforms[0].helix_ids)
    lengths = [
        np.linalg.norm(atoms[(*a, "O3'")] - atoms[(*b, "P")])
        for a, b in backbone_continuation_edges(saved)
        if ids.intersection((a[0], b[0]))
    ]
    assert packet["warnings"]
    assert packet["curved_bonds"] == pytest.approx(
        dict(count=8, min_nm=min(lengths), max_nm=max(lengths))
    )


def test_opposed_layers_leave_clearance_on_the_same_corner(session):
    from backend.api.routes_corner import ApplyMiter, apply_phase_miter

    initial = editor.create_bundle(
        list(np.ndindex(4, 6)),
        321,
        lattice=LatticeType.SQUARE,
        name="Offset cross braces",
        ligate_adjacent=False,
    )
    apply_phase_miter(
        ApplyMiter(
            expected_design_id=initial.id,
            expected_revision=state.revision(),
            cluster_id=initial.cluster_transforms[0].id,
            position_bp=160,
            angle_deg=90,
            direction_deg=0,
            assignment="TT",
        )
    )
    d = state.get_or_404()
    faces = ["row+", "row+"]
    a = add(request(d, [94, 272], faces, [-2, -2]))
    query = request(a, [94, 272], faces).model_copy(update=dict(placement_end=0))
    choices = preview(query)
    assert choices["valid"], choices

    def available(offset):
        return any(
            lo <= 94 <= hi
            for lane in choices["lanes"]
            if lane["offset"] == offset
            for lo, hi in lane["ranges"]
        )

    assert not available(-2)
    assert available(2)
    b = add(request(a, [48, 226], faces, [2, 2]))
    spans = []
    for c in b.cluster_transforms[-2:]:
        x = np.concatenate(
            [
                deformed_nucleotide_arrays(b.find_helix(hid), b)["axis_points"][:, 0]
                for hid in c.helix_ids
            ]
        )
        spans.append((x.min(), x.max()))
    assert spans[1][0] - spans[0][1] == pytest.approx(6.75)
    assert audit(b)["status"] == "verified"


@pytest.mark.parametrize("size", [4, 5])
def test_placement_lanes_apply_and_replay(session, size):
    d = source("H", size=size)
    r = request(d, [80, 80], ["row+", "row-"])
    for i in range(2):
        packet = preview(r.model_copy(update={"placement_end": i}))
        assert packet["valid"], packet
        assert packet["preview_token"] is None
        assert packet["field"] == "lateral_layer"
        lanes = [item["offset"] for item in packet["lanes"]]
        assert lanes == [j - (size - 2) / 2 for j in range(size - 1)]
        assert all(l["ranges"] == [(24, 136)] for l in packet["lanes"])
        r.sites[i].lateral_layer = lanes[-1 if i else 0]
    saved = add(r)
    from backend.api.routes_cluster_join import edit_preview

    assert "placement_end" not in saved.feature_log[-1].params
    edit = r.model_copy(
        update=dict(placement_end=1, expected_revision=state.revision())
    )
    assert edit_preview(saved.feature_log[-1].id, edit)["lanes"] == packet["lanes"]
    assert audit(saved)["status"] == "verified"


def test_honeycomb_face_placement(session):
    from tests.test_brace import request as standard_request

    d = source("H", lattice=LatticeType.HONEYCOMB)
    r = standard_request(d, "H")
    for i in range(2):
        packet = preview(r.model_copy(update={"placement_end": i}))
        assert packet["valid"], packet
        assert packet["field"] == "lateral_nm"
        r.sites[i].lateral_nm = packet["lanes"][0]["offset"]
    assert audit(add(r))["status"] == "verified"


def test_independent_azimuth(session):
    from fastapi import HTTPException
    from backend.api.routes_cluster_join import edit_preview
    from backend.core.brace import registration
    from backend.core.phase_join import _pose

    d = source("H", size=2)
    r = request(d, [80, 80], ["row+", "row-"])
    for s, angle in zip(r.sites, [15.25, -10.5]):
        s.azimuth_deg = angle
    _, _, _, ends = registration(d, r, "preview")
    np.testing.assert_allclose(_pose(ends[0][2])[1], _pose(ends[1][2])[1], atol=1e-8)
    p = preview(r)
    assert p["valid"], p["errors"]
    assert [j["azimuth_deg"] for j in p["ends"]] == [15.25, -10.5]
    bad = r.model_copy(deep=True, update={"preview_token": p["preview_token"]})
    bad.sites[1].azimuth_deg += 1
    with pytest.raises(HTTPException):
        apply(bad)
    apply(r.model_copy(update={"preview_token": p["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    row = saved.feature_log[-1]
    assert row.params["brace_version"] == 6
    assert [s["azimuth_deg"] for s in row.params["solution"]["ends"]] == [15.25, -10.5]
    assert audit(saved)["status"] == "verified"
    edit = r.model_copy(deep=True, update={"expected_revision": state.revision()})
    edit.sites[0].azimuth_deg = 8
    assert edit_preview(row.id, edit)["valid"]


def test_ring_automatic_azimuth_replay(session):
    from backend.api.part_brace import replay

    d = ring_source()
    misaligned = request(d, [340, 81], ["column+", "column+"])
    refusal = preview(misaligned)
    assert not refusal["valid"] and not refusal.get("preview_token")
    assert "No common roll" in refusal["errors"][0]
    assert state.get_or_404() == d
    r = request(d, [340, 80], ["column+", "column+"])
    drag = preview(r.model_copy(update={"drag_preview": True}))
    assert drag["valid"] and not drag["preview_token"]
    assert [c["azimuth_deg"] for c in drag["rotations"]] == pytest.approx(
        [0, 12.1006343697]
    )
    saved = add(r)
    assert saved.cluster_transforms[:2] == d.cluster_transforms
    assert saved.deformations == d.deformations
    row = saved.feature_log[-1]
    assert all("azimuth_deg" not in s for s in row.params["sites"])
    assert row.params["solution"]["ends"][1]["azimuth_deg"] == pytest.approx(
        12.1006343697
    )
    assert audit(saved)["status"] == "verified"
    row.params["solution"]["ends"][1]["azimuth_deg"] += 1
    with pytest.raises(ValueError, match="registration"):
        replay(d, row.params)


def test_repeated_skew_brace_between_parallel_hosts(session):
    d = source("H", size=2)
    faces = ["row+", "row-"]
    first = request(d, [48, 48], faces)
    for s in first.sites:
        s.azimuth_deg = 12
    d = add(first)
    second = request(d, [112, 112], faces)
    drag = preview(second.model_copy(update={"drag_preview": True}))
    assert drag["valid"], drag
    assert [r["azimuth_deg"] for r in drag["rotations"]] == pytest.approx([12, 12])
    saved = add(second)
    assert saved.cluster_transforms[:-1] == d.cluster_transforms
    assert audit(saved)["status"] == "verified"


def test_bounded_skew_station_fit(session):
    from backend.api.part_brace import replay

    d = ring_source()
    shaft = d.cluster_transforms[1]
    axis = Rotation.from_quat(shaft.rotation).apply([0, 0, 1])
    for drift in [0.011, 0.009]:
        d = editor.transform_cluster(
            shaft.id, translation=shaft.translation + drift * axis, log=True
        )
        r = request(d, [340, 80], ["column+", "column+"])
        if drift > 0.01:
            assert "No common roll" in preview(r)["errors"][0]
            assert state.get_or_404() == d
    saved = add(r)
    assert saved.cluster_transforms[:2] == d.cluster_transforms
    params = saved.feature_log[-1].params
    assert params["brace_version"] == 7
    end = params["solution"]["ends"][1]
    assert end["station_offset_nm"] == pytest.approx(-0.009)
    assert audit(saved)["status"] == "verified"
    end["station_offset_nm"] *= -1
    with pytest.raises(ValueError, match="station correction"):
        replay(d, params)


def test_add_revolute_after_miter_preserves_existing_frame(session):
    before = source("A")
    assert before.lattice_frames
    create_revolute(RevoluteRequest(cells=[(12, 0), (12, 1)], radius_nm=12))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.cluster_transforms[:2] == before.cluster_transforms
    assert saved.lattice_frames[: len(before.lattice_frames)] == before.lattice_frames
    assert set(saved.deformations[-1].affected_helix_ids) == set(
        saved.cluster_transforms[-1].helix_ids
    )
    assert audit(saved)["status"] == "verified"


def test_off_center_spoke_corrects_only_straight_station(session):
    d = ring_source(depth=4)
    shaft = d.cluster_transforms[1]
    axis = Rotation.from_quat(shaft.rotation).apply([0, 0, 1])
    for shift in (0.16, 0.167):
        d = editor.transform_cluster(
            shaft.id, translation=shaft.translation + shift * axis, log=True
        )
        r = request(d, [340, 86], ["column+", "column+"], [-1, 0])
        if shift == 0.16:
            assert not preview(r)["valid"]
    saved = add(r)
    assert saved.cluster_transforms[:2] == d.cluster_transforms
    ends = saved.feature_log[-1].params["solution"]["ends"]
    assert not ends[0].get("station_offset_nm")
    assert ends[1]["station_offset_nm"] == pytest.approx(0.079)
    assert audit(saved)["status"] == "verified"
