"""Import option "Reconstruct features for NADOC": caDNAno / scadnano rebuilt from native features."""
import json
from pathlib import Path
from uuid import uuid4

import pytest

from backend.core.import_reconstruction import (
    ReconstructionRefused,
    compile_reconstruction,
    topology_differences,
    unsupported_features,
)

ROOT = Path(__file__).resolve().parents[1]
SQUARE_CADNANO = ROOT / "Examples/cadnano/2x4sq.json"
# Labelled helices with a gap (the empty middle helix is skipped by the importer),
# a terminal 5-nt extension, and an unpaired staple on its own helix.
TINY_SCADNANO = {
    "version": "0.19.0", "grid": "square",
    "helices": [{"grid_position": [0, 0]}, {"grid_position": [0, 1]}, {"grid_position": [0, 2]}],
    "strands": [
        {"color": "#0066cc", "is_scaffold": True, "domains": [{"helix": 0, "forward": True, "start": 0, "end": 32}]},
        {"color": "#f74308", "domains": [{"helix": 0, "forward": False, "start": 0, "end": 16},
                                         {"extension_num_bases": 5}]},
        {"color": "#57bb00", "domains": [{"helix": 0, "forward": False, "start": 16, "end": 32}]},
        {"color": "#888888", "domains": [{"helix": 2, "forward": True, "start": 0, "end": 32}]},
    ],
}


@pytest.fixture
def client_doc():
    from fastapi.testclient import TestClient

    from backend.api import doc_context, state
    from backend.api.main import app

    doc = f"__import_reconstruction__{uuid4()}"
    token = doc_context.set_current_doc(doc)
    try:
        yield TestClient(app), {"X-NADOC-Doc": doc}, state
    finally:
        state.drop_doc(doc)
        doc_context.reset_current_doc(token)


def _kinds(design):
    from backend.core.part_history_proof import command_rows
    return [kind for _, kind, _ in command_rows(design, 10_000)]


def _assert_native(client, headers, state, response):
    assert response.status_code == 200, response.text
    body = response.json()
    receipt = body["reconstruction"]
    assert receipt["status"] == "reconstructed", receipt
    assert receipt["proof"]["status"] == "verified"
    assert body["import_history"] == {"status": "verified", "native_editable": True}
    design = state.get_or_404()
    kinds = _kinds(design)
    assert not any("import" in kind for kind in kinds)
    assert design.recipe_root is not None and design.recipe_root.kind == "empty"
    return body, design, kinds


def test_cadnano_square_rebuilds_exactly_from_native_features(client_doc, monkeypatch):
    import backend.api.import_reconstruction_recording as recording

    client, headers, state = client_doc
    content = SQUARE_CADNANO.read_text()
    plain = client.post("/api/design/import/cadnano", json={"content": content}, headers=headers).json()
    assert "reconstruction" not in plain
    # The pinned importer issues fresh identities per import, so compare inside the route:
    # its target (renamed into native identities) against the rebuilt part.
    compared = []

    def spy(target, rebuilt):
        compared.append((len(target.helices), len(rebuilt.helices), len(target.strands), len(rebuilt.strands)))
        result = topology_differences(target, rebuilt)
        compared.append(result)
        return result
    monkeypatch.setattr(recording, "topology_differences", spy)
    response = client.post("/api/design/import/cadnano", json={"content": content, "reconstruct": True},
                           headers=headers)
    body, design, kinds = _assert_native(client, headers, state, response)
    assert {"helix-add-at-cell", "strand-add", "crossover-place-batch", "strand-sequence"} <= set(kinds)
    assert any("recentring translation" in note for note in body["reconstruction"]["notes"])
    (nh_t, nh_r, ns_t, ns_r), differences = compared
    assert differences == [] and nh_t == nh_r == len(design.helices) and ns_t == ns_r == len(design.strands)
    assert body["reconstruction"]["geometry_residual_nm"] < 1e-6


def test_scadnano_labels_extensions_and_overhangs_rebuild(client_doc):
    client, headers, state = client_doc
    response = client.post("/api/design/import/scadnano", headers=headers, json={
        "content": json.dumps(TINY_SCADNANO), "name": "tiny", "reconstruct": True})
    body, design, kinds = _assert_native(client, headers, state, response)
    assert {"helix-label", "extension-upsert"} <= set(kinds)
    assert sorted(h.label for h in design.helices) == ["0", "2"]
    assert len(design.extensions) == 1 and design.extensions[0].end == "three_prime"
    assert "Helix 1 has no strand domains and was skipped." in body["import_warnings"]


def test_refusal_keeps_the_ordinary_import_and_explains(client_doc, monkeypatch):
    client, headers, state = client_doc
    import backend.api.import_reconstruction_recording as recording

    def refuse(*_args, **_kwargs):
        raise ReconstructionRefused("This import has features without a native editor operation yet",
                                    code="reconstruction_unsupported", items=["3 off-lattice helices"])
    monkeypatch.setattr(recording, "compile_reconstruction", refuse)
    response = client.post("/api/design/import/cadnano", headers=headers,
                           json={"content": SQUARE_CADNANO.read_text(), "reconstruct": True})
    assert response.status_code == 200
    body = response.json()
    assert body["reconstruction"] == {"status": "refused", "code": "reconstruction_unsupported",
                                      "detail": "This import has features without a native editor operation yet",
                                      "items": ["3 off-lattice helices"]}
    assert any("cadnano-import" in kind for kind in _kinds(state.get_or_404()))


def test_unassigned_extra_bases_and_unsupported_records_are_listed_without_identities():
    from backend.core.scadnano import import_scadnano

    data = json.loads(json.dumps(TINY_SCADNANO))
    target, _ = import_scadnano(data)
    assert unsupported_features(target) == []
    helix = target.helices[0]
    odd = target.copy_with(helices=[helix.model_copy(update={"grid_pos": None}), *target.helices[1:]])
    issues = unsupported_features(odd)
    assert issues == ["1 off-lattice helices"]
    assert not any(h.id in issue for h in target.helices for issue in issues)
    with pytest.raises(ReconstructionRefused) as caught:
        compile_reconstruction(odd, name="x", source_sha256="0" * 64, source_label="x")
    assert caught.value.code == "reconstruction_unsupported"


def test_topology_comparison_detects_a_changed_strand():
    from backend.core.scadnano import import_scadnano

    target, _ = import_scadnano(json.loads(json.dumps(TINY_SCADNANO)))
    changed = target.copy_with(strands=[s.model_copy(update={"color": "#000000"}) if i == 1 else s
                                        for i, s in enumerate(target.strands)])
    assert topology_differences(target, changed) == ["1 changed strands"]


def test_helix_label_is_a_recorded_replayable_feature(client_doc):
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history

    client, headers, state = client_doc
    client.post("/api/design/import/scadnano", headers=headers, json={
        "content": json.dumps(TINY_SCADNANO), "name": "tiny", "reconstruct": True})
    helix = state.get_or_404().helices[0]
    response = client.patch(f"/api/design/helices/{helix.id}/label", json={"label": " Arm A "}, headers=headers)
    assert response.status_code == 200, response.text
    design = state.get_or_404()
    assert design.find_helix(helix.id).label == "Arm A"
    assert _kinds(design)[-1] == "helix-label"
    assert assess_part_history(design, execute=execute, dependencies=dependencies)["status"] == "verified"
    too_long = client.patch(f"/api/design/helices/{helix.id}/label", json={"label": "x" * 33}, headers=headers)
    assert too_long.status_code == 422
    cleared = client.patch(f"/api/design/helices/{helix.id}/label", json={"label": "  "}, headers=headers)
    assert cleared.status_code == 200 and state.get_or_404().find_helix(helix.id).label is None


@pytest.mark.slow
@pytest.mark.headless
def test_voltron_body_cadnano_rebuilds_exactly(client_doc):
    """The caDNAno source of the Voltron core body (59 helices, ~1,400 native steps)."""
    client, headers, state = client_doc
    response = client.post("/api/design/import/cadnano", headers=headers, json={
        "content": (ROOT / "Examples/VoltronCore.json").read_text(), "reconstruct": True})
    body, design, _ = _assert_native(client, headers, state, response)
    assert len(design.helices) == 59 and body["reconstruction"]["geometry_residual_nm"] < 1e-6


def test_scadnano_wildcard_bases_import_as_n_and_reconstruct(client_doc):
    """scadnano writes '?' for an unassigned base; NADOC's placeholder is N."""
    from backend.core.scadnano import import_scadnano

    data = json.loads(json.dumps(TINY_SCADNANO))
    data["strands"][1]["sequence"] = "ACGT" + "?" * 12 + "??TT?"     # domain + 5-nt 3′ extension
    # A 3-nt loopout joining helix 2 to helix 0 replaces the second helix-0 staple.
    data["strands"][3]["domains"] = [{"helix": 2, "forward": True, "start": 0, "end": 32}, {"loopout": 3},
                                     {"helix": 0, "forward": False, "start": 16, "end": 32}]
    data["strands"][3]["sequence"] = "A" * 32 + "?G?" + "C" * 16
    del data["strands"][2]
    design, warnings = import_scadnano(json.loads(json.dumps(data)))
    staple = design.strands[1]
    assert staple.sequence == "ACGT" + "N" * 12
    assert [e.sequence for e in design.extensions] == ["NNTTN"]
    assert [j.extra_bases for j in [*design.crossovers, *design.forced_ligations] if j.extra_bases] == ["NGN"]
    assert "17 unassigned scadnano bases ('?') imported as N." in warnings
    assert not any("?" in (s.sequence or "") for s in design.strands)

    # Reconstruction (a lone loopout junction would be 100% forced ligations and correctly
    # trips the bond-review gate, so rebuild only the domain and extension wildcards).
    wild = json.loads(json.dumps(TINY_SCADNANO))
    wild["strands"][1]["sequence"] = "ACGT" + "?" * 12 + "??TT?"
    client, headers, state = client_doc
    response = client.post("/api/design/import/scadnano", headers=headers, json={
        "content": json.dumps(wild), "name": "wild", "reconstruct": True})
    body, rebuilt, _ = _assert_native(client, headers, state, response)
    assert "15 unassigned scadnano bases ('?') imported as N." in body["import_warnings"]
    assert [e.sequence for e in rebuilt.extensions] == ["NNTTN"]
    assert "ACGT" + "N" * 12 in {s.sequence for s in rebuilt.strands}


def test_helix_trim_is_the_geometry_preserving_inverse_of_extend(client_doc):
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.design_geometry import _geometry_for_design
    from backend.core.import_reconstruction import nucleotide_positions
    from backend.core.part_history_contract import assess_part_history

    client, headers, state = client_doc
    client.post("/api/design/import/scadnano", headers=headers, json={
        "content": json.dumps(TINY_SCADNANO), "name": "tiny", "reconstruct": True})
    helix = state.get_or_404().helices[0]
    positions = nucleotide_positions(_geometry_for_design)
    before = positions(state.get_or_404())
    lo, hi = helix.bp_start, helix.bp_start + helix.length_bp - 1
    assert client.patch(f"/api/design/helices/{helix.id}/extend", headers=headers,
                        json={"lo_bp": lo - 7, "hi_bp": hi + 9}).status_code == 200
    response = client.patch(f"/api/design/helices/{helix.id}/trim", headers=headers, json={"lo_bp": lo, "hi_bp": hi})
    assert response.status_code == 200, response.text
    design = state.get_or_404()
    trimmed = design.find_helix(helix.id)
    assert (trimmed.bp_start, trimmed.length_bp) == (helix.bp_start, helix.length_bp)
    assert trimmed.phase_offset == pytest.approx(helix.phase_offset)
    for end in ("axis_start", "axis_end"):
        assert getattr(trimmed, end).to_array() == pytest.approx(getattr(helix, end).to_array(), abs=1e-9)
    after = positions(design)
    assert after.keys() == before.keys()
    assert max(max(abs(a - b) for a, b in zip(after[k], before[k], strict=True)) for k in before) < 1e-9
    assert _kinds(design)[-1] == "helix-trim"
    assert assess_part_history(design, execute=execute, dependencies=dependencies)["status"] == "verified"
    cut = client.patch(f"/api/design/helices/{helix.id}/trim", headers=headers, json={"lo_bp": lo + 1, "hi_bp": hi})
    assert cut.status_code == 409 and "occupied" in cut.json()["detail"]
    outside = client.patch(f"/api/design/helices/{helix.id}/trim", headers=headers, json={"lo_bp": lo - 1, "hi_bp": hi})
    assert outside.status_code == 422


def test_reconstructed_tracks_equal_the_imported_tracks(client_doc):
    """Extend + trim reproduce each importer track, so no full-array tracks are left behind."""
    from backend.core.scadnano import import_scadnano

    target, _ = import_scadnano(json.loads(json.dumps(TINY_SCADNANO)))
    client, headers, state = client_doc
    response = client.post("/api/design/import/scadnano", headers=headers, json={
        "content": json.dumps(TINY_SCADNANO), "name": "tiny", "reconstruct": True})
    body, design, _ = _assert_native(client, headers, state, response)
    assert sorted((h.bp_start, h.length_bp) for h in design.helices) == \
        sorted((h.bp_start, h.length_bp) for h in target.helices)
    assert not any("full source array" in note for note in body["reconstruction"]["notes"])


def test_imported_domain_clusters_are_recorded_as_make_cluster(client_doc):
    """Importer groupings with domain references replay as ordinary Make Cluster features."""
    from backend.api.import_reconstruction_recording import _authored_clusters, _cluster_key, _record_after_construction
    from backend.core.models import ClusterRigidTransform, DomainRef

    client, headers, state = client_doc
    client.post("/api/design/import/scadnano", headers=headers, json={
        "content": json.dumps(TINY_SCADNANO), "name": "tiny", "reconstruct": True})
    rebuilt = state.get_or_404().model_copy(deep=True)
    strand = next(s for s in rebuilt.strands if s.domains[0].helix_id == rebuilt.helices[0].id)
    group = ClusterRigidTransform(name="Arm", helix_ids=[rebuilt.helices[0].id],
                                  domain_ids=[DomainRef(strand_id=strand.id, domain_index=0)])
    target = rebuilt.copy_with(cluster_transforms=[*rebuilt.cluster_transforms, group])
    recorded = _record_after_construction(rebuilt, target, [])
    keys = [_cluster_key(c) for c in _authored_clusters(recorded)]
    assert keys.count(_cluster_key(group)) == 1  # domain references survive as a Make Cluster feature
