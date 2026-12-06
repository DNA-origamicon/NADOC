"""Face selection, placement, native routing and history parity."""

import numpy as np
import pytest
from tests.test_cluster_join_t import native_source
from backend.core.join_end_side import (
    EndSideJoinRequest,
    face_catalog,
    place_end_side,
    frame,
    propose_end_side,
)


def request(d, f, m, **values):
    return EndSideJoinRequest(
        method="end_to_side",
        fixed_cluster_id=f,
        moving_cluster_id=m,
        side_face="row-",
        end_face="end",
        expected_design_id=d.id,
        expected_revision=0,
        **values,
    )


@pytest.mark.slow
def test_face_placement_all_rolls_and_ends():
    d, f, m = native_source()
    before = d.model_dump_json()
    catalog = face_catalog(d)
    assert all(
        c["eligible"] and len(c["faces"]) == 6
        for c in catalog["clusters"]
        if c["cluster_id"] in (f, m)
    )
    for entry in catalog["clusters"]:
        if entry["eligible"]:
            assert len(entry["display_frame"]["axes"]) == 16
            assert all(
                len(a["start"]) == len(a["end"]) == 3
                for a in entry["display_frame"]["axes"]
            )
    host = frame(d, next(c for c in d.cluster_transforms if c.id == f))
    for side in ("row-", "row+", "column-", "column+"):
        target = next(x for x in host["faces"] if x["id"] == side)
        for end in ("start", "end"):
            for roll in range(4):
                body = request(
                    d, f, m, attachment_bp=40, quarter_turns=roll
                ).model_copy(update={"side_face": side, "end_face": end})
                moved, report = place_end_side(d, body)
                stem = frame(
                    moved, next(c for c in moved.cluster_transforms if c.id == m)
                )
                face = next(x for x in stem["faces"] if x["id"] == end)
                assert np.allclose(face["normal"], -np.array(target["normal"]))
                expected = np.array(target["center"]) + host["axis"] * host["rise"] * (
                    40 - (host["lo"] + host["hi"]) / 2
                )
                assert np.allclose(face["center"], expected)
                assert report["attachment_bp"] == 40
    assert d.model_dump_json() == before
    with pytest.raises(ValueError, match="Attachment bp"):
        place_end_side(d, request(d, f, m, attachment_bp=999))


@pytest.mark.slow
@pytest.mark.parametrize("depth", [1, 2])
def test_end_side_routing_replays(depth):
    from backend.api.part_corner_join_commands import recorded_candidate, parameters
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history

    d, f, m = native_source()
    body = request(d, f, m, short_connection_offset_bp=1, corner_depth=depth, algorithm_version=3)
    candidate, report = propose_end_side(d, body, identity_seed="end-side-test")
    saved = recorded_candidate(d, candidate, parameters(body, "end-side-test"))
    proof = assess_part_history(saved, execute=execute, dependencies=dependencies)
    assert proof["status"] == "verified", proof
    assert report["method"] == "end_to_side"
    assert len(report["cuts"]) == 8 * depth


@pytest.mark.slow
def test_end_side_api_native_preview_apply_and_reopen(monkeypatch):
    from backend.api import state
    from backend.api.doc_context import _skip_geometry
    from backend.api.routes_cluster_join import router
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.core.models import Design
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history

    monkeypatch.setattr(state, "_sessions", {})
    d, f, m = native_source()
    state.set_design(d)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    faces = client.get("/design/cluster-join/faces").json()
    body = request(d, f, m).model_dump()
    body["expected_revision"] = faces["revision"]
    catalog = client.post("/design/cluster-join/arrangements", json=body)
    assert catalog.status_code == 200 and len(catalog.json()["arrangements"]) == 1
    body["arrangement_id"] = catalog.json()["arrangements"][0]["id"]
    pose = client.post("/design/cluster-join/placement", json=body)
    assert pose.status_code == 200 and pose.json()["valid"]
    assert pose.json()["native_preview"]["component_kind"] == "corner-preview-dna"
    assert pose.json()["native_preview"]["nucleotides"]
    assert state.get_or_404().model_dump_json() == d.model_dump_json(), pose.text
    preview = client.post("/design/cluster-join/preview", json=body)
    assert preview.status_code == 200 and preview.json()["valid"], preview.text[:2000]
    report = preview.json()
    assert report["native_preview"]["component_kind"] == "corner-preview-dna"
    assert report["geometry"]["join_clashes"] == 0
    assert report['corner_library']['lookup_attempted'] is False
    from backend.api import part_corner_join_commands
    with monkeypatch.context() as patch:
        patch.setattr(part_corner_join_commands, 'propose',
                      lambda *a, **k: pytest.fail('Identical preview rebuilt native routing'))
        patch.setattr(part_corner_join_commands, 'geometry_report',
                      lambda *a, **k: pytest.fail('Identical preview repeated validation'))
        repeated = client.post('/design/cluster-join/preview', json=body).json()
    assert repeated['reused_native_solution'] is True
    assert repeated['native_preview'] == report['native_preview']
    rejected = client.post(
        "/design/cluster-join/apply",
        json={
            **body,
            "arrangement_id": "m3:0,0,-1;1,2,1",
            "preview_token": report["preview_token"],
        },
    )
    assert rejected.status_code == 409
    assert state.get_or_404().model_dump_json() == d.model_dump_json()
    token = _skip_geometry.set(True)
    try:
        result = client.post(
            "/design/cluster-join/apply",
            json={**body, "preview_token": report["preview_token"]},
        )
    finally:
        _skip_geometry.reset(token)
    assert result.status_code == 200, result.text[:1000]
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.feature_log[-1].label == "End to side"
    assert saved.feature_log[-1].params["arrangement_id"] == body["arrangement_id"]
    assert saved.feature_log[-1].params["algorithm_version"] == 4
    assert (
        assess_part_history(saved, execute=execute, dependencies=dependencies)["status"]
        == "verified"
    )


@pytest.mark.slow
def test_headless_actions_match_ui_and_invalidate_checked_preview(monkeypatch):
    from backend.api import state
    from backend.api.headless_join import EndToSide

    monkeypatch.setattr(state, "_sessions", {})
    d, f, m = native_source()
    state.set_design(d)
    join = (
        EndToSide()
        .select_side_cluster(f)
        .select_side("row-")
        .select_end_cluster(m)
        .select_end("end")
    )
    choices = join.arrangements()["arrangements"]
    assert len(choices) == 1
    join.checked = "retired-preview"
    join.select_arrangement(choices[0]["id"])
    assert join.values["arrangement_id"] == choices[0]["id"] and join.checked is None
    with pytest.raises(ValueError, match="available"):
        join.select_arrangement("missing")
    join.set_attachment_bp(40).rotate(3).set_corner_depth(2).set_seam_limit(8)
    assert "arrangement_id" not in join.values
    report = join.placement()
    assert report["attachment_bp"] == 40 and report["quarter_turns"] == 3
    join.checked = "retired-preview"
    join.center()
    assert join.checked is None and join.values["attachment_bp"] == 47
    with pytest.raises(ValueError, match="Preview"):
        join.apply()
    join.select_side("row+")
    assert "moving_cluster_id" not in join.values and "end_face" not in join.values
    join.reset()
    assert "fixed_cluster_id" not in join.values


@pytest.mark.slow
def test_nondefault_arrangement_native_check_is_read_only_and_fail_closed(monkeypatch):
    from backend.api import state
    from backend.api.routes_cluster_join import router
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setattr(state, "_sessions", {})
    d, f, m = native_source()
    state.set_design(d)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    revision = client.get("/design/cluster-join/faces").json()["revision"]
    body = request(d, f, m).model_dump()
    body["expected_revision"] = revision
    catalog = client.post("/design/cluster-join/arrangements", json=body).json()
    assert len(catalog["arrangements"]) == 1
    body["arrangement_id"] = "m3:0,0,-1;1,2,1"
    assert client.post("/design/cluster-join/apply", json=body).status_code == 409
    response = client.post("/design/cluster-join/preview", json=body)
    assert response.status_code == 200, response.text[:2000]
    result = response.json()
    if result["valid"]:
        assert result["arrangement"]["id"] == body["arrangement_id"]
        assert result["preview_token"]
        assert (
            result["geometry"]["join_clashes"]
            == result["geometry"]["ring_piercings"]
            == 0
        )
    else:
        assert result["errors"]
        # Even if the report includes a hash for diagnostics, no checked receipt
        # may authorize Apply for a failed native candidate.
        rejected = client.post(
            "/design/cluster-join/apply",
            json={**body, "preview_token": result.get("preview_token")},
        )
        assert rejected.status_code == 409
    assert state.get_or_404().model_dump_json() == d.model_dump_json()
