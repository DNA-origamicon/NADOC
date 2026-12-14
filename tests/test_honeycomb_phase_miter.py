"""Production honeycomb miter, native representation and feature history."""
import json

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import crud, headless_build as editor, state
from backend.api.part_phase_miter_commands import build
from backend.api.routes_corner import (
    ApplyMiter, PreviewMiter, apply_phase_miter, edit_phase_miter, preview_phase_miter,
)
from backend.core import phase_miter_honeycomb as hc
from backend.core.atomistic import build_atomistic_model
from backend.core.atomistic_clash_display import atomistic_clash_report
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.models import Design, LatticeType
from backend.core.phase_miter import ASSIGNMENTS, DIGEST, reconstruct
from backend.core.phase_miter_ports import port_bounds
from backend.core.ring_piercing import model_piercings
from scripts.agent_structure_guard import audit, publish
from tests.test_phase_miter import assert_miter_connections, source

HC = LatticeType.HONEYCOMB


def test_reviewed_honeycomb_coefficients():
    # A base atom on a five-base donor in the independently evaluated 150° control.
    expected = [
        (13.272135503, 23.0325614464, 16.9975501285),
        (13.7553939777, 22.8004928326, 17.2235381343),
        (14.1059715559, 23.0996577825, 16.6461314657),
        (13.2225858607, 23.0706840724, 16.954726718),
        (13.3079922468, 22.940672746, 17.049313164),
        (14.0798677733, 22.9496981992, 16.7699062811),
    ]
    for assignment, point in zip(ASSIGNMENTS, expected, strict=True):
        xyz, start, counts = reconstruct(150, 326, assignment, honeycomb=True)
        assert counts[126] == 5 and start[126] == 49
        np.testing.assert_allclose(xyz[126, 0, 13], point, atol=1e-8, rtol=0)
    for offset in range(21):
        reconstruct(90, 315 + offset, "TT", honeycomb=True)


def preview_and_commit(angle, bp, feature_id=None, *, direction=0):
    before = state.copy_for_persist()
    args = dict(**source(), position_bp=bp, angle_deg=angle, direction_deg=direction)
    preview = json.loads(preview_phase_miter(PreviewMiter(**args), feature_id).body)
    assert state.copy_for_persist() == before
    candidate = preview["candidate"]
    assert candidate["representation"] == "native-full-v1"
    body = ApplyMiter(**args, assignment=preview["assignment"], preview_token=preview["preview_token"])
    if feature_id:
        assert len(preview["guide_source"]["helices"]) == len(before[0].helices) // 2
        result = edit_phase_miter(feature_id, body)
    else:
        result = apply_phase_miter(body)
    payload = json.loads(result.body)
    assert payload["nucleotides_compact"] == candidate["nucleotides_compact"]
    assert payload["design"]["strands"] == candidate["display_topology"]["strands"]
    assert candidate["miter_regions"] == {
        h.id: [h.phase_miter.moving, *port_bounds(h)] for h in state.copy_for_persist()[0].helices
    }
    return state.copy_for_persist()[0]


def reopened(doc, path):
    publish(doc, path)
    saved = Design.model_validate_json(path.read_bytes())
    proof = audit(saved)
    assert proof["status"] == "verified" and not proof["recovery_snapshots_used"]
    return saved


def test_honeycomb_full_apply_edit_revert_delete(tmp_path):
    with editor.scratch_session(HC):
        editor.create_bundle([(-3, 4), (-2, 4), (-2, 5)], 113, lattice=HC, ligate_adjacent=False)
        prior = state.copy_for_persist()[0]
        doc = preview_and_commit(90, 56)
        row = doc.feature_log[-1]
        assert row.params["table_sha256"] == hc.DIGEST and not row.params.get("depth_sha256")
        assert len(backbone_continuation_edges(doc)) == 6
        assert all(h.phase_miter.version == 3 for h in doc.helices)
        assert all(h.phase_miter.position_bp == 329 for h in doc.helices)
        assert all(h.bp_start <= port_bounds(h)[0] <= port_bounds(h)[1] < h.bp_start + h.length_bp
                   for h in doc.helices)
        with pytest.raises(ValueError, match="lattice"):
            build(prior, {**row.params, "table_sha256": DIGEST})
        assert_miter_connections(doc, build_atomistic_model(doc))
        editor.rename_cluster(prior.cluster_transforms[0].id, "Fixed arm")
        edited = preview_and_commit(75, 63, row.id)
        saved = reopened(edited, tmp_path / "__e2e__hc_edit.nadoc")
        assert saved.feature_log[-2].id == row.id and "75° at 63 bp" in saved.feature_log[-2].label
        assert saved.cluster_transforms[0].name == "Fixed arm"
        assert [h.id for h in saved.helices] == [h.id for h in doc.helices]
        assert all(h.phase_miter.position_bp == 315 for h in saved.helices)
        assert_miter_connections(saved, build_atomistic_model(saved))
        index = len(prior.feature_log)
        crud.revert_to_before_feature(index)
        reverted = state.get_or_404()
        assert reverted.helices == prior.helices and reverted.strands == prior.strands
        assert reverted.cluster_transforms == prior.cluster_transforms
        assert len(reverted.feature_log) == index
        state.undo()
        assert state.get_or_404().feature_log[-2].id == row.id
        crud.delete_feature(index)
        deleted = reopened(state.get_or_404(), tmp_path / "__e2e__hc_delete.nadoc")
        assert deleted.helices == prior.helices and deleted.strands == prior.strands
        assert deleted.cluster_transforms[0].name == "Fixed arm"
        assert [e.id for e in deleted.feature_log] == [e.id for e in edited.feature_log if e.id != row.id]


def test_honeycomb_delete_preserves_dependency_decision():
    with editor.scratch_session(HC):
        editor.create_bundle([(0, 0), (0, 1)], 97, lattice=HC, ligate_adjacent=False)
        prior = state.copy_for_persist()[0]
        doc = preview_and_commit(150, 53)
        editor.rename_cluster(doc.cluster_transforms[-1].id, "Moving side")
        before = state.copy_for_persist()
        index = len(prior.feature_log)
        assert crud.delete_feature(index)["needs_cascade_decision"]
        assert state.copy_for_persist() == before
        crud.delete_feature(index, cascade=True)
        assert state.get_or_404().helices == prior.helices
        assert state.get_or_404().cluster_transforms == prior.cluster_transforms


@pytest.mark.parametrize("cells,bp", [([(0, 0), (8, 0)], 64), ([(0, 0), (7, 1)], 20)])
def test_honeycomb_refuses_outside_table_without_mutation(cells, bp):
    with editor.scratch_session(HC):
        editor.create_bundle(cells, 129, lattice=HC, ligate_adjacent=False)
        before = state.copy_for_persist()
        with pytest.raises(HTTPException) as exc:
            preview_phase_miter(PreviewMiter(**source(), angle_deg=150, position_bp=bp, direction_deg=0))
        assert exc.value.status_code == 422
        assert state.copy_for_persist() == before


@pytest.mark.slow
def test_honeycomb_64_helix_full_native_contacts(tmp_path):
    with editor.scratch_session(HC):
        editor.create_bundle(list(np.ndindex(8, 8)), 673, lattice=HC, ligate_adjacent=False)
        saved = reopened(preview_and_commit(150, 326), tmp_path / "__e2e__hc64_miter.nadoc")
        assert len(backbone_continuation_edges(saved)) == 128
        model = build_atomistic_model(saved)
        assert len(model.atoms) == 970960
        assert_miter_connections(saved, model)
        assert atomistic_clash_report(model)["count"] == 0
        assert not model_piercings(model)
