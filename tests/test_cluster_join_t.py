"""Depth contract, native construction, replay, and fail-closed T routing."""

import pytest
from backend.core.join_t_plan import layer_pairs, plan_t_layers
from backend.core.cluster_join_t import TCornerJoinRequest, propose_t_join


def test_layers_move_from_outer_stem_to_inner():
    assert layer_pairs(list(range(4)), list(range(4)), 1) == [(0, 0, -1), (0, 3, 1)]
    assert layer_pairs(list(range(4)), list(range(4)), 2) == [
        (0, 0, -1),
        (1, 1, -1),
        (0, 3, 1),
        (1, 2, 1),
    ]
    for depth in (0, 3, True):
        with pytest.raises(ValueError, match="depth"):
            layer_pairs(list(range(4)), list(range(4)), depth)


def native_source(size=4):
    from backend.api import headless_build as hb
    from backend.api.doc_context import _skip_geometry
    from backend.core.models import LatticeType
    from scipy.spatial.transform import Rotation

    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.SQUARE):
            d = hb.create_bundle(
                [(r, c) for r in range(size) for c in range(size)],
                96,
                lattice=LatticeType.SQUARE,
                name="__e2e__corner_t",
                ligate_adjacent=True,
            )
            first = [h.id for h in d.helices]
            d = hb.add_cluster("Crossbar", first)
            fixed = next(c.id for c in d.cluster_transforms if c.name == "Crossbar")
            d = hb.extrude_segment(
                [(r + size + 2, c) for r in range(size) for c in range(size)],
                64,
                0,
                ligate_adjacent=True,
                separate_fresh_extrusions=False,
            )
            second = [h.id for h in d.helices if h.id not in first]
            d = hb.add_cluster("Stem", second)
            moving = next(c.id for c in d.cluster_transforms if c.name == "Stem")
            # Crossbar along Z; stem along +Y. Its layers occupy Z around bp48.
            d = hb.transform_cluster(
                moving,
                rotation=Rotation.from_euler("x", -90, degrees=True).as_quat().tolist(),
                translation=[0, -30, 16.3 + (size + 2) * 2.25],
                pivot=[0, 0, 0],
                log=True,
            )
            d = hb.auto_scaffold(seamless=True)
            return d.model_copy(deep=True), fixed, moving
    finally:
        _skip_geometry.reset(token)


def request(d, f, m, depth=1):
    return TCornerJoinRequest(
        method="corner_t",
        fixed_cluster_id=f,
        moving_cluster_id=m,
        corner_depth=depth,
        expected_design_id=d.id,
        expected_revision=0,
    )


@pytest.mark.slow
@pytest.mark.parametrize("depth", [1, 2])
def test_native_t_depth_and_replay(depth):
    from backend.api.part_corner_join_commands import parameters, recorded_candidate
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.corner_seam_placement import corner_insert_links

    d, f, m = native_source()
    body = request(d, f, m, depth)
    original = d.model_dump_json()
    result, report = propose_t_join(d, body, identity_seed="t-depth-test")
    assert d.model_dump_json() == original
    assert len(report["cuts"]) == depth * 8
    assert len(report["bridges"]) == 32
    assert sum(b["strand_kind"] == "staple" for b in report["bridges"]) == 16
    assert {b["role"] for b in report["bridges"]} == (
        {"corner", "short"} if depth == 1 else {"corner"}
    )
    saved = recorded_candidate(d, result, parameters(body, "t-depth-test"))
    assert len(corner_insert_links(saved)) == 32
    proof = assess_part_history(saved, execute=execute, dependencies=dependencies)
    assert proof["status"] == "verified", proof


@pytest.mark.slow
def test_face_orientation_rejection():
    d, f, m = native_source()
    clusters = [
        c.model_copy(update={"rotation": [0, 0, 0, 1]}) if c.id == m else c
        for c in d.cluster_transforms
    ]
    with pytest.raises(ValueError, match="perpendicular"):
        plan_t_layers(
            d.model_copy(update={"cluster_transforms": clusters}), request(d, f, m)
        )


@pytest.mark.slow
@pytest.mark.parametrize("depth", [1, 2])
def test_t_final_geometry(depth):
    from backend.api.part_corner_join_commands import (
        parameters,
        recorded_candidate,
        geometry_report,
    )

    d, f, m = native_source()
    body = request(d, f, m, depth).model_copy(update={"short_connection_offset_bp": 1})
    result, report = propose_t_join(d, body, identity_seed="t-geometry")
    result = recorded_candidate(d, result, parameters(body, "t-geometry"))
    clusters = {c.id: set(c.helix_ids) for c in result.cluster_transforms}
    checks = geometry_report(
        result, {b["id"] for b in report["bridges"]}, clusters[m], clusters[f]
    )
    assert checks["join_clashes"] == 0, checks
    assert checks["ring_piercings"] == 0, checks
    assert checks["max_seam_bond_nm"] <= 0.2, checks


@pytest.mark.slow
def test_t_api_search_apply_and_reopen(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.api.main import app
    from backend.api import state
    from backend.core.models import Design
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history

    d, f, m = native_source()
    monkeypatch.setattr(state, "_sessions", {})
    state.set_design(d)
    client = TestClient(app)
    body = (
        request(d, f, m)
        .model_copy(update={"expected_revision": state.revision()})
        .model_dump(mode="json")
    )
    response = client.post("/api/design/cluster-join/preview", json=body)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["valid"], report
    assert report["short_connection_offset_bp"] == 1
    assert state.get_or_404().model_dump_json() == d.model_dump_json()
    body["preview_token"] = report["preview_token"]
    response = client.post(
        "/api/design/cluster-join/apply?skip_geometry=true", json=body
    )
    assert response.status_code == 200, response.text
    # Serialization/reopening in memory exercises the actual persisted contract;
    # no diagnostic part file bypasses the publication guard.
    reopened = Design.model_validate_json(state.get_or_404().model_dump_json())
    proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
    assert proof["status"] == "verified", proof
    assert state.undo()
    assert len(state.get_or_404().forced_ligations) == len(d.forced_ligations)


def test_free_corner_replay_is_not_legacy_refinement():
    from backend.api.part_join_command import is_cluster_corner

    assert not is_cluster_corner(
        {"mode": "free", "method": "corner", "fixed_cluster_id": "a"}
    )
    assert is_cluster_corner({"method": "corner", "fixed_cluster_id": "a"})
