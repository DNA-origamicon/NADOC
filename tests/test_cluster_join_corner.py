"""Experimental Corner Join: the approved routed socket and fail-closed guards.

The portable fixture retains all 170 native source commands, including the two
final user edits. Rebuilds record every command through GeneratedHistory.
"""

import json
from pathlib import Path

import pytest
from backend.core.cluster_join_corner import (
    CornerJoinRequest,
    propose_corner_join,
    seam_inputs,
)
from backend.api.part_corner_join_commands import (
    parameters,
    recorded_candidate,
    geometry_report,
)


def source(name="__e2e__corner_join_socket"):
    from backend.api.generated_history import GeneratedHistory
    from backend.api.part_proof_commands import execute
    from backend.core.part_history_contract import create_empty_part
    from backend.api.part_corner_join_commands import CornerJoinSettings

    path = Path(__file__).parent / "fixtures/corner_join/routed_socket_recipe.json"
    history = GeneratedHistory(create_empty_part(name, "SQUARE"), CornerJoinSettings())
    for i, row in enumerate(json.loads(path.read_text())["commands"]):
        before = history.design
        kind, params = row["kind"], row["params"]
        after = execute(kind, before, params)
        history.record(before, after, kind, kind, params, str(i), scoped=False)
    return history.design


def request(design):
    clusters = {c.name: c.id for c in design.cluster_transforms}
    return CornerJoinRequest(
        method="corner",
        fixed_cluster_id=clusters["T crossbar"],
        moving_cluster_id=clusters["T stem"],
        expected_design_id=design.id,
        expected_revision=0,
    )


def test_opposed_corner_routing_and_native_replay():
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.corner_seam_placement import corner_insert_links

    s = source()
    before = s.model_dump_json()
    body = request(s)
    d, r = propose_corner_join(s, body, identity_seed="corner-regression")
    assert s.model_dump_json() == before
    assert len(d.scaffolds()) == 1
    assert d.crossovers == s.crossovers
    assert r["added_connector_nt"] == 38
    assert [(c["host_bp"], c["shaft_bp"]) for c in r["cuts"]] == [
        (40, 2),
        (54, 3),
        (41, 2),
        (54, 4),
        (40, 2),
        (54, 3),
    ]
    h3 = s.helices[3].id
    ends = [
        (f.three_prime_bp if f.three_prime_helix_id == h3 else f.five_prime_bp)
        for f in d.forced_ligations
        if h3 in (f.three_prime_helix_id, f.five_prime_helix_id)
    ]
    assert sorted(ends) == [47, 48]
    assert not corner_insert_links(d)  # ID shape alone is never placement authority.
    d = recorded_candidate(s, d, parameters(body, "corner-regression"))
    assert d.feature_log[:-1] == s.feature_log
    assert len(corner_insert_links(d)) == 12
    proof = assess_part_history(d, execute=execute, dependencies=dependencies)
    assert proof["status"] == "verified", proof


def test_selection_and_orientation_guards():
    s = source()
    b = request(s)
    with pytest.raises(ValueError, match="different"):
        seam_inputs(s, b.model_copy(update={"moving_cluster_id": b.fixed_cluster_id}))
    with pytest.raises(ValueError, match="existing routed"):
        seam_inputs(s.copy_with(forced_ligations=[]), b)
    clusters = [
        c.model_copy(update={"rotation": [0, 0, 0, 1]})
        if c.id == b.moving_cluster_id
        else c
        for c in s.cluster_transforms
    ]
    with pytest.raises(ValueError, match="perpendicular"):
        propose_corner_join(
            s.copy_with(cluster_transforms=clusters), b, identity_seed="invalid"
        )


@pytest.mark.slow
def test_final_native_atoms_match_reviewed_corner():
    s = source()
    b = request(s)
    d, r = propose_corner_join(s, b, identity_seed="corner-atoms")
    d = recorded_candidate(s, d, parameters(b, "corner-atoms"))
    c = {x.id: set(x.helix_ids) for x in s.cluster_transforms}
    report = geometry_report(
        d,
        {x["id"] for x in r["bridges"]},
        c[b.moving_cluster_id],
        c[b.fixed_cluster_id],
    )
    assert report["join_clashes"] == 0
    assert report["ring_piercings"] == 0
    assert report["other_contacts"] == 35
    assert report["max_seam_bond_nm"] == pytest.approx(0.1752092403963463, abs=1e-6)


@pytest.mark.slow
def test_api_requires_checked_preview_and_preserves_atomic_history():
    from fastapi.testclient import TestClient
    from backend.api.main import app
    from backend.api import state
    from backend.core.part_history_proof import command_rows

    s = source()
    state.set_design(s)
    current, revision = state.copy_for_persist()
    body = (
        request(current)
        .model_copy(update={"expected_revision": revision})
        .model_dump(mode="json")
    )
    client = TestClient(app)
    assert client.post("/api/design/cluster-join/apply", json=body).status_code == 409
    preview = client.post("/api/design/cluster-join/preview", json=body)
    assert preview.status_code == 200, preview.text
    report = preview.json()
    assert report["valid"], report
    body["preview_token"] = report["preview_token"]
    applied = client.post("/api/design/cluster-join/apply", json=body)
    assert applied.status_code == 200, applied.text
    result, _ = state.copy_for_persist()
    assert len(result.scaffolds()) == 1
    assert list(command_rows(result, 4000))[-1][2]["method"] == "corner"
    assert client.post("/api/design/cluster-join/apply", json=body).status_code == 409
