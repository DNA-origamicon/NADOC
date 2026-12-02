"""File / Save Selection as New Part: history slicing proven by independent replay."""
import pytest

from backend.api import crud
from backend.api.part_selection_save import derive_part
from backend.core import models as m
from backend.core.part_history_contract import create_empty_part
from backend.core.part_selection_extract import SelectionExtractError
from tests.test_group_organization_history import _append, _verified

SEED_A = "11111111-1111-4111-8111-111111111111"
SEED_B = "22222222-2222-4222-8222-222222222222"


def _bundle(cells, seed, row_id):
    params = crud.BundleRequest(cells=cells, length_bp=21, name="Source", history_seed=seed).model_dump(mode="json")
    return m.SnapshotLogEntry(id=row_id, op_kind="bundle-create", label="Bundle A",
                              params={**params, "_proof_version": 1})


def _segment(cells, seed, row_id):
    params = crud.BundleSegmentRequest(cells=cells, length_bp=30, history_seed=seed).model_dump(mode="json")
    return m.SnapshotLogEntry(id=row_id, op_kind="extrude-segment", label="Extrude B",
                              params={**params, "_proof_version": 1})


def _pose(cluster_id, row_id, translation):
    return m.ClusterOpLogEntry(id=row_id, cluster_id=cluster_id, proof_version=1, translation=translation,
                               rotation=[0, 0, 0, 1], pivot=[0, 0, 0])


def _cluster_of(design, helix_id):
    return next(c for c in design.cluster_transforms if helix_id in c.helix_ids)


@pytest.fixture(scope="module")
def two_extrusions():
    """Bundle A, separate extrusion B, then one later pose on each extrusion."""
    design = create_empty_part("Two extrusions", "HONEYCOMB")
    design = _append(design, _bundle([[0, 0], [0, 1]], SEED_A, "row-A"))
    design = _append(design, _segment([[4, 4], [4, 5]], SEED_B, "row-B"))
    design = _append(design, _pose(_cluster_of(design, "h_XY_0_0").id, "pose-A", [3, 0, 0]))
    design = _append(design, _pose(_cluster_of(design, "h_XY_4_4").id, "pose-B", [0, 0, 2]))
    _verified(design)
    return design


def _ids(items):
    return sorted(item.id for item in items)


def test_saving_one_extrusion_keeps_only_its_features(two_extrusions):
    source_json = two_extrusions.model_dump_json()
    part, receipt = derive_part(two_extrusions, [{"kind": "cluster", "id": _cluster_of(two_extrusions, "h_XY_4_4").id}],
                                name="Only B")
    assert [row["id"] for row in receipt["retained"]] == ["row-B", "pose-B"]
    assert [row["id"] for row in receipt["excluded"]] == ["row-A", "pose-A"]
    assert _ids(part.helices) == ["h_XY_4_4", "h_XY_4_5"]
    assert _ids(part.strands) == [s.id for s in sorted(two_extrusions.strands, key=lambda s: s.id) if "4_" in s.id]
    cluster = _cluster_of(part, "h_XY_4_4")
    assert cluster.translation == [0, 0, 2] and len(part.cluster_transforms) == 1
    assert [e.id for e in part.feature_log] == ["row-B", "pose-B"]
    assert part.id != two_extrusions.id and part.metadata.name == "Only B"
    assert receipt["proof"] == {"status": "verified", "checked_commands": 2}
    # Reported context changes, never silent ones.
    assert any("lattice frame" in note for note in receipt["notes"])
    assert any("Cluster 2" in note for note in receipt["notes"])
    # Regenerated snapshots contain no excluded entity.
    from backend.api import state
    for entry in part.feature_log:
        if entry.feature_type == "snapshot":
            post = state.decode_design_snapshot(entry.post_state_gz_b64)
            assert not {h.id for h in post.helices} & {"h_XY_0_0", "h_XY_0_1"}
    _verified(part)
    assert two_extrusions.model_dump_json() == source_json


def test_saving_the_first_extrusion_by_strand_drops_the_later_one(two_extrusions):
    part, receipt = derive_part(two_extrusions, [{"kind": "strand", "id": "scaf_XY_0_0"},
                                                 {"kind": "strand", "id": "scaf_XY_0_1"}], name="Only A")
    assert [row["id"] for row in receipt["retained"]] == ["row-A", "pose-A"]
    assert _ids(part.helices) == ["h_XY_0_0", "h_XY_0_1"]
    assert _cluster_of(part, "h_XY_0_0").translation == [3, 0, 0]
    _verified(part)


def test_feature_creating_unselected_helices_is_refused():
    design = _append(create_empty_part("One bundle", "HONEYCOMB"),
                     _bundle([[0, 0], [0, 1]], SEED_A, "row-A"))
    with pytest.raises(SelectionExtractError) as caught:
        derive_part(design, [{"kind": "domain", "strandId": "scaf_XY_0_0", "domainIndex": 0}], name="Half")
    assert caught.value.code == "selection_feature_overlap"
    assert caught.value.features == [{"id": "row-A", "label": "Bundle A"}]


def test_extrusion_after_moving_another_cluster_is_independent():
    """B extruded after A was posed is not registered in A's frame; A's pose stays behind."""
    design = create_empty_part("Moved frame", "HONEYCOMB")
    design = _append(design, _bundle([[0, 0], [0, 1]], SEED_A, "row-A"))
    design = _append(design, _pose(_cluster_of(design, "h_XY_0_0").id, "pose-A", [5, 0, 0]))
    design = _append(design, _segment([[4, 4], [4, 5]], SEED_B, "row-B"))
    part, receipt = derive_part(design, [{"kind": "strand", "id": "scaf_XY_4_4"},
                                         {"kind": "strand", "id": "scaf_XY_4_5"}], name="B")
    assert [row["id"] for row in receipt["retained"]] == ["row-B"]
    _verified(part)


def test_verification_gate_rejects_changed_entities_and_moved_geometry(two_extrusions):
    from backend.core.part_selection_extract import compare_extraction, selection_scope

    scope = selection_scope(two_extrusions, frozenset({"h_XY_4_4", "h_XY_4_5"}))
    changed = two_extrusions.copy_with(strands=[
        s.model_copy(update={"color": "#123456"}) if s.id == "scaf_XY_4_4" else s for s in two_extrusions.strands])
    trimmed = changed.copy_with(
        helices=[h for h in changed.helices if h.id in scope.target_ids],
        strands=[s for s in changed.strands if s.id in scope.target_ids],
        cluster_transforms=[c for c in changed.cluster_transforms if c.id in scope.target_ids])
    still = lambda design, helices: {("n",): (0.0, 0.0, 0.0)}
    with pytest.raises(SelectionExtractError) as caught:
        compare_extraction(two_extrusions, trimmed, scope, [], geometry=still)
    assert caught.value.code == "selection_hidden_dependency" and caught.value.entities == ["scaf_XY_4_4"]
    exact = trimmed.copy_with(strands=[s for s in two_extrusions.strands if s.id in scope.target_ids])
    calls = iter([{("n",): (0.0, 0.0, 0.0)}, {("n",): (0.0, 0.0, 0.5)}])
    with pytest.raises(SelectionExtractError) as caught:
        compare_extraction(two_extrusions, exact, scope, [], geometry=lambda *_: next(calls))
    assert caught.value.code == "selection_geometry_mismatch"
    assert compare_extraction(two_extrusions, exact, scope, [], geometry=still) == []


def test_unsupported_and_empty_selections_are_refused(two_extrusions):
    for refs, code in (([], "empty_selection"), ([{"kind": "protein", "id": "x"}], "unsupported_selection"),
                       ([{"kind": "strand", "id": "missing"}], "stale_selection")):
        with pytest.raises(SelectionExtractError) as caught:
            derive_part(two_extrusions, refs, name="X")
        assert caught.value.code == code


def test_route_writes_new_file_and_leaves_open_part_unchanged(two_extrusions, tmp_path, monkeypatch):
    from uuid import uuid4

    from fastapi.testclient import TestClient

    from backend.api import assembly, doc_context, state
    from backend.api.main import app
    from backend.core.models import Design

    monkeypatch.setattr(assembly, "_WORKSPACE_DIR", tmp_path)
    doc = f"__selection_save__{uuid4()}"
    token = doc_context.set_current_doc(doc)
    try:
        state.load_design(two_extrusions)
        revision = state._sessions[doc].revision
        before = state._sessions[doc].design.model_dump_json()
        client = TestClient(app)
        body = {"path": "parts/only_b.nadoc", "selection": [{"kind": "strand", "id": "scaf_XY_4_4"},
                {"kind": "strand", "id": "scaf_XY_4_5"}], "expected_revision": revision}
        response = client.post("/api/design/save-selection-as-part", json=body, headers={"X-NADOC-Doc": doc})
        assert response.status_code == 201, response.text
        saved = Design.from_json((tmp_path / "parts/only_b.nadoc").read_text())
        assert _ids(saved.helices) == ["h_XY_4_4", "h_XY_4_5"]
        assert [e.id for e in saved.feature_log] == ["row-B", "pose-B"]
        _verified(saved.copy_with(loadouts=[], active_loadout_id=None, last_editable_loadout_id=None))
        assert state._sessions[doc].revision == revision
        assert state._sessions[doc].design.model_dump_json() == before
        again = client.post("/api/design/save-selection-as-part", json=body, headers={"X-NADOC-Doc": doc})
        assert again.status_code == 409
        refused = client.post("/api/design/save-selection-as-part", headers={"X-NADOC-Doc": doc},
                              json={**body, "path": "parts/half.nadoc", "selection": [{"kind": "protein", "id": "p"}]})
        assert refused.status_code == 422 and refused.json()["detail"]["code"] == "unsupported_selection"
        assert not (tmp_path / "parts/half.nadoc").exists()
    finally:
        state.drop_doc(doc)
        doc_context.reset_current_doc(token)


def _bridged(design):
    """Hand-joined strand from extrusion B onto extrusion A: the selection must be cut to separate."""
    def bridge(strand):
        if strand.id != "scaf_XY_4_4":
            return strand
        other = next(s for s in design.strands if s.id == "scaf_XY_0_0").domains[0]
        return strand.model_copy(update={"domains": [*strand.domains, other]})
    return design.copy_with(strands=[bridge(s) for s in design.strands])


def test_boundary_strand_reports_the_required_cut_sites(two_extrusions):
    bridged = _bridged(two_extrusions)
    with pytest.raises(SelectionExtractError) as caught:
        derive_part(bridged, [{"kind": "cluster", "id": _cluster_of(bridged, "h_XY_4_4").id}], name="B")
    issue = caught.value.as_issue()
    assert issue["code"] == "selection_needs_cut"
    assert "nicked or cut" in issue["detail"]
    inside = next(s for s in bridged.strands if s.id == "scaf_XY_4_4").domains[-2]
    outside = next(s for s in bridged.strands if s.id == "scaf_XY_0_0").domains[0]
    assert issue["cuts"] == [{"kind": "strand_junction", "strand_id": "scaf_XY_4_4",
                              "from": {"helix_id": inside.helix_id, "bp": inside.end_bp},
                              "to": {"helix_id": outside.helix_id, "bp": outside.start_bp},
                              "leaves_selection": True}]
    assert issue["cut_count"] == 1


def test_posed_cluster_spanning_the_boundary_is_a_cut(two_extrusions):
    from backend.core.part_selection_extract import selection_scope

    cluster = _cluster_of(two_extrusions, "h_XY_4_4")
    wide = two_extrusions.copy_with(cluster_transforms=[
        c.model_copy(update={"helix_ids": [*c.helix_ids, "h_XY_0_0"]}) if c.id == cluster.id else c
        for c in two_extrusions.cluster_transforms])
    with pytest.raises(SelectionExtractError) as caught:
        selection_scope(wide, frozenset({"h_XY_4_4", "h_XY_4_5"}))
    assert caught.value.code == "selection_needs_cut"
    assert {"kind": "cluster", "id": cluster.id, "name": cluster.name} in caught.value.cuts


def test_preview_route_classifies_without_writing(two_extrusions, tmp_path, monkeypatch):
    from uuid import uuid4

    from fastapi.testclient import TestClient

    from backend.api import assembly, doc_context, state
    from backend.api.main import app

    monkeypatch.setattr(assembly, "_WORKSPACE_DIR", tmp_path)
    client = TestClient(app)
    selection = [{"kind": "cluster", "id": _cluster_of(two_extrusions, "h_XY_4_4").id}]
    for design, expect in ((two_extrusions, 200), (_bridged(two_extrusions), 422)):
        doc = f"__selection_preview__{uuid4()}"
        token = doc_context.set_current_doc(doc)
        try:
            state.load_design(design)
            before = (state._sessions[doc].revision, state._sessions[doc].design.model_dump_json())
            response = client.post("/api/design/save-selection-as-part/preview", headers={"X-NADOC-Doc": doc},
                                   json={"selection": selection, "expected_revision": before[0]})
            assert response.status_code == expect, response.text
            if expect == 200:
                assert response.json()["status"] == "separable"
                assert [r["id"] for r in response.json()["retained"]] == ["row-B", "pose-B"]
            else:
                assert response.json()["detail"]["code"] == "selection_needs_cut"
                assert response.json()["detail"]["cut_count"] == 1
            assert (state._sessions[doc].revision, state._sessions[doc].design.model_dump_json()) == before
        finally:
            state.drop_doc(doc)
            doc_context.reset_current_doc(token)
    assert not any(tmp_path.rglob("*.nadoc"))


def test_strand_and_its_own_overhang_are_not_a_cut(two_extrusions):
    """Mutually referencing records (strand ↔ overhang) on selected helices stay inside the scope."""
    from backend.core.part_selection_extract import selection_scope

    strand = next(s for s in two_extrusions.strands if s.id == "scaf_XY_4_4")
    tagged = strand.model_copy(update={"domains": [
        strand.domains[0].model_copy(update={"overhang_id": "ovhg_test"}), *strand.domains[1:]]})
    design = two_extrusions.copy_with(
        strands=[tagged if s.id == strand.id else s for s in two_extrusions.strands],
        overhangs=[m.OverhangSpec(id="ovhg_test", helix_id="h_XY_4_4", strand_id=strand.id)])
    scope = selection_scope(design, frozenset({"h_XY_4_4", "h_XY_4_5"}))
    assert {"ovhg_test", strand.id} <= scope.target_ids
    # Reaching an unselected helix still makes both a boundary.
    with pytest.raises(SelectionExtractError) as caught:
        selection_scope(_bridged(design), frozenset({"h_XY_4_4", "h_XY_4_5"}))
    assert caught.value.code == "selection_needs_cut"
    assert [c["kind"] for c in caught.value.cuts] == ["strand_junction", "other"]
