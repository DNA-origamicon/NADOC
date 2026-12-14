"""Production phase miter. Exercise real part commands and isolated replay."""
import json

import numpy as np
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.api import headless_build as editor, state
from backend.api.part_phase_miter_commands import Command, Parameters
from backend.api.routes_assign_sequences import _ScaffoldSeqBody, assign_scaffold_sequence_endpoint
from backend.api.routes_corner import ApplyMiter, CheckMiter, apply_phase_miter, check_phase_miter
from backend.core.models import Design, LatticeType
from backend.core.phase_miter import ASSIGNMENTS, DIGEST, RISE, reconstruct, tail_sites
from scripts.agent_structure_guard import audit, publish


def bundle():
    editor.create_bundle(list(np.ndindex(8, 8)), 513, lattice=LatticeType.SQUARE,
                         name="Miter test", ligate_adjacent=False)


def source():
    d, revision = state.copy_for_persist()
    return dict(expected_design_id=d.id, expected_revision=revision, cluster_id=d.cluster_transforms[0].id)


def test_six_calibrated_glycosidic_positions():
    # Independently reconstructed coordinates of the same inner lane in the
    # approved v1 table. Check sequence order as well as the attachment gate.
    expected = [
        (15.740009031, 16.616117237, -62.305057458),
        (16.003504725, 16.527161239, -62.591400757),
        (15.740009031, 16.616117237, -62.305057458),
        (16.243560473, 16.830631112, -62.316879585),
        (15.944317617, 16.543340141, -62.609568168),
        (15.653640004, 16.878738149, -62.432697024),
    ]
    for assignment, point in zip(ASSIGNMENTS, expected, strict=True):
        xyz, _, counts = reconstruct(150, 287, assignment)
        assert counts[126] == 2
        np.testing.assert_allclose(xyz[126, 0, 13] - [0, 0, 287 * RISE], point, atol=1e-8, rtol=0)


@pytest.mark.parametrize("change", [
    {"angle_deg": 4.99}, {"angle_deg": 180}, {"position_bp": 0}, {"position_bp": -1},
    {"direction_deg": -0.01}, {"direction_deg": 360}, {"direction_deg": True},
    {"direction_deg": "12.5"}, {"direction_deg": float("nan")}, {"angle_deg": True}, {"ligate": True},
])
def test_no_interpolation_or_routing(change):
    with pytest.raises(ValidationError):
        Parameters.model_validate(dict(cluster_id="c", position_bp=256, angle_deg=5, direction_deg=0) | change)


def test_reject_stale_source_and_unsupported_sequence():
    with editor.scratch_session(LatticeType.SQUARE):
        bundle()
        initial = source()
        assert check_phase_miter(CheckMiter(**initial)) == {"assignment": "TT", "unassigned": True}
        editor.assign_scaffold_sequence(custom_sequence="C" * 513,
                                        strand_id=state.get_or_404().strands[0].id)
        latest = source()
        assert "unavailable" in check_phase_miter(CheckMiter(**latest))
        for selection, status in [(initial, 409), (latest, 422)]:
            with pytest.raises(HTTPException) as exc:
                apply_phase_miter(ApplyMiter(**selection, position_bp=256, angle_deg=5,
                                             direction_deg=0, assignment="TT"))
            assert exc.value.status_code == status
            assert source() == latest


@pytest.mark.slow
def test_apply_sequence_and_replay(tmp_path):
    with editor.scratch_session(LatticeType.SQUARE):
        bundle()
        assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(
            scaffold_name="custom", custom_sequence="C" * 513, cluster_id=source()["cluster_id"]))
        editor.assign_staple_sequences()
        selection = source()
        assert check_phase_miter(CheckMiter(**selection)) == {"assignment": "CG", "unassigned": False}
        req = ApplyMiter(**selection, position_bp=287, angle_deg=150, direction_deg=0, assignment="CG")
        response = apply_phase_miter(req)
        assert response.status_code == 201
        data = json.loads(response.body)
        assert data["validation"]["passed"]
        assert len(state.undo()[0].helices) == 64
        d, _ = state.redo()
        assert len(d.helices) == 128 and len(d.strands) == 128
        assert not d.forced_ligations and not d.crossovers and not d.atomistic_reference
        assert len(d.cluster_transforms) == 2
        assert d.feature_log[-1].op_kind == "phase-miter"
        assert d.feature_log[-1].params["_proof_version"] == 3
        assert Command.model_validate(d.feature_log[-1].params).table_sha256 == DIGEST
        sites = tail_sites(d)
        assert len(sites) == 504
        for key in sites:
            hid, bp, direction = key
            bucket = data["nucleotides_compact"][hid][direction]
            assert bucket["pv"][bucket["bp"].index(bp)] == "authored-residue-o5-v1"
        for strand in d.strands:
            letter = "C" if strand.strand_type.value == "scaffold" else "G"
            assert strand.sequence == letter * sum(abs(s.end_bp-s.start_bp)+1 for s in strand.domains)
        from backend.core.design_geometry import native_full_nucleotide_at
        from backend.core.models import Direction
        hid, bp, direction = next(iter(sites))
        bucket = data["nucleotides_compact"][hid][direction]
        anchor = native_full_nucleotide_at(d.find_helix(hid), d, bp, Direction(direction))
        assert anchor["backbone_position"] == bucket["bb"][bucket["bp"].index(bp)]
        path = tmp_path / "__e2e__miter.nadoc"
        publish(d, path)
        reopened = Design.model_validate_json(path.read_bytes())
        assert reopened.feature_log[-1].params == d.feature_log[-1].params
        proof = audit(reopened)
        assert proof["status"] == "verified" and proof["commands"] == 4
        assert not proof["recovery_snapshots_used"]


def test_reference_preserves_depth_checkerboard_and_phase():
    from backend.core.phase_miter import reference_bp, reference_lane

    for origin in (-7, -2, 0, 3, 12):
        for col in range(-16, 17):
            for depth in range(8):
                row = origin + depth
                r, c = reference_lane(row, col, origin)
                assert r == depth and 0 <= c < 8
                assert (r + c) % 2 == (row + col) % 2
                assert reference_lane(row, col + 8, origin) == (r, c)
            with pytest.raises(ValueError, match="eight"):
                reference_lane(origin + 8, col, origin)
    for bp in range(1, 1025):
        assert 256 <= reference_bp(bp) <= 287
        assert (reference_bp(bp) - bp) % 32 == 0


def assert_miter_connections(doc, model):
    atoms = {(a.helix_id, a.bp_index, a.direction, a.name): a
             for a in model.atoms if a.name in ("P", "O3'")}
    bonds = set(model.bonds)
    ports = {}
    for strand in doc.strands:
        if not strand.is_scaffold:
            src, dst = strand.domains
            assert strand.routing_seed == []
            assert doc.find_helix(src.helix_id).grid_pos == doc.find_helix(dst.helix_id).grid_pos
            assert doc.find_helix(src.helix_id).phase_miter.moving == (src.direction.value == "REVERSE")
        for d in strand.domains:
            h = doc.find_helix(d.helix_id)
            key = (h.grid_pos, strand.is_scaffold)
            donor = h.phase_miter.moving == (d.direction.value == "REVERSE")
            bp, name = (d.end_bp, "O3'") if donor else (d.start_bp, "P")
            ports.setdefault(key, {})[donor] = atoms[h.id, bp, d.direction.value, name]
    assert len(ports) == len(doc.helices)
    for (_, scaffold), pair in ports.items():
        a, b = pair[True], pair[False]
        assert a.strand_id == b.strand_id
        assert (a.serial, b.serial) in bonds
        assert abs(np.linalg.norm([a.x-b.x, a.y-b.y, a.z-b.z]) - .1607) < 1e-8


def test_shifted_sparse_footprint_closes_on_native_atoms(tmp_path):
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_clash_display import atomistic_clash_report
    from backend.core.ring_piercing import piercing_report

    # Odd outer row, negative cells, a hole, and the column wrap.
    cells = [(-3, -6), (-3, 2), (-3, 3), (-1, 3), (0, 3)]
    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle(cells, 129, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        selection = source()
        assert check_phase_miter(CheckMiter(**selection, position_bp=64))["assignment"] == "TT"
        apply_phase_miter(ApplyMiter(**selection, position_bp=64, angle_deg=70,
                                     direction_deg=0, assignment="TT"))
        d, _ = state.copy_for_persist()
        assert len(d.strands) == 2 * len(cells)
        assert d.cluster_transforms[-1].pivot == [0, -3 * 2.25, 64 * RISE]
        path = tmp_path / "__e2e__sparse_miter.nadoc"
        publish(d, path)
        reopened = Design.model_validate_json(path.read_bytes())
        assert audit(reopened)["status"] == "verified"
        model = build_atomistic_model(reopened)
        assert_miter_connections(reopened, model)
        assert atomistic_clash_report(model)["count"] == 0
        assert piercing_report(reopened, model=model)["ok"]


@pytest.mark.parametrize("cells,length,plane,reason", [
    ([(0, 0), (8, 0)], 513, 256, "No verified miter"),
    ([(1, 1), (3, 1)], 41, 20, "Insufficient length"),
])
def test_no_wrapping_depth_or_clipping_short_arms(cells, length, plane, reason):
    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle(cells, length, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        selection = source()
        with pytest.raises(HTTPException) as exc:
            apply_phase_miter(ApplyMiter(**selection, position_bp=plane, angle_deg=150,
                                         direction_deg=0, assignment="TT"))
        assert exc.value.status_code == 422 and reason in exc.value.detail
        assert source() == selection


def test_reviewed_depth_coverage_and_attachments():
    from backend.core.phase_miter_depth import check_coverage, deep_chain

    count = 0
    for angle, offset in [(5, 1), (90, 0), (150, 15)]:
        check_coverage(list(np.ndindex(16, 24)), angle, 416 + offset)
        for depth in range(8, 16):
            for col in (0, 1):
                for di in (0, 1):
                    z, root = deep_chain(angle, 256 + offset, depth, col, di)
                    assert 2 <= len(z) <= 7 and np.isfinite(z).all()
                    assert (root > 256 + offset) == bool(di)
                    count += 1
    for offset in range(1, 32):
        check_coverage([(0, 0), (15, 0)], 90, 256 + offset)
        for di in (0, 1):
            deep_chain(90, 256 + offset, 15, 0, di)
            count += 1
        with pytest.raises(ValueError, match="depths 0 and 15"):
            check_coverage([(0, 0), (7, 0), (15, 0)], 90, 256 + offset)
        with pytest.raises(ValueError, match="No verified"):
            check_coverage([(0, 1), (15, 1)], 90, 256 + offset)
    assert count == 158


def test_replayed_deep_footprint_preserves_approved_correction(tmp_path):
    from backend.core.phase_miter_depth import DEPTH_DIGEST
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_clash_display import atomistic_clash_report
    from backend.core.ring_piercing import piercing_report

    with editor.scratch_session(LatticeType.SQUARE):
        cells = [(3, -1), (15, -1), (15, 0), (18, 0)]
        editor.create_bundle(cells, 131, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        before = source()
        with pytest.raises(HTTPException):
            apply_phase_miter(ApplyMiter(**before, position_bp=64, angle_deg=5,
                                         direction_deg=0, assignment="TT"))
        assert source() == before
        apply_phase_miter(ApplyMiter(**before, position_bp=65, angle_deg=5,
                                     direction_deg=0, assignment="TT"))
        doc, _ = state.copy_for_persist()
        path = tmp_path / "__e2e__deep_miter.nadoc"
        publish(doc, path)
        restored = Design.model_validate_json(path.read_bytes())
        assert audit(restored)["status"] == "verified"
        assert restored.feature_log[-1].params["depth_sha256"] == DEPTH_DIGEST
        assert sum(h.phase_miter.version == 2 for h in restored.helices) == 6
        model = build_atomistic_model(restored)
        assert_miter_connections(restored, model)
        assert atomistic_clash_report(model)["count"] == 0
        assert piercing_report(restored, model=model)["ok"]


def test_equal_bp_staple_is_a_continuation_in_full_and_surface():
    from scipy.spatial import cKDTree
    from backend.core.atomistic import build_atomistic_model, surface_atom_cloud
    from backend.core.backbone_continuations import backbone_continuation_edges

    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle([(0, 0), (0, 1)], 65, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        response = apply_phase_miter(ApplyMiter(**source(), position_bp=32, angle_deg=10,
                                               direction_deg=0, assignment="TT"))
        assert json.loads(response.body)["validation"]["passed"]
        assert "geometry;dur=" in response.headers["server-timing"]
        doc, _ = state.copy_for_persist()
        edges = backbone_continuation_edges(doc)
        assert len(edges) == 4 and any(a[1] == b[1] for a, b in edges)
        cloud, *_ = surface_atom_cloud(doc)
        for fast in (False, True):
            model = build_atomistic_model(doc, fast_bridges=fast)
            assert_miter_connections(doc, model)
            coords = [(a.x, a.y, a.z) for a in model.atoms]
            assert len(cloud) == len(coords)
            assert cKDTree(cloud).query(coords)[0].max() < 1e-5
        assert all(len(s.domains) == 2 for s in doc.strands)


def test_legacy_open_and_connected_proof_versions():
    from backend.api.part_phase_miter_commands import dependencies
    from backend.core.part_overlay_commands import proof_version_supported

    for version in (1, 2, 3):
        params = dict(_proof_version=version, operation_id="0" * 32, table_sha256=DIGEST,
                      angle_deg=10, position_bp=32, assignment="TT", direction_deg=0, cluster_id="bundle")
        assert Command.model_validate(params).proof_version == version
        assert dependencies(params).known and proof_version_supported("phase-miter", version)
    assert proof_version_supported("phase-miter", 4)
    assert proof_version_supported("phase-miter", 5)
    assert not proof_version_supported("phase-miter", 6)


@pytest.mark.parametrize("paired", [False, True])
def test_adaptive_mixed_sequence_staples_and_replay(tmp_path, paired, monkeypatch):
    from backend.core import phase_miter_fit
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_clash_display import atomistic_clash_report
    from backend.core.ring_piercing import piercing_report

    with editor.scratch_session(LatticeType.SQUARE):
        cells = [(0, 0), (0, 1), (1, 0), (1, 1)]
        editor.create_bundle(cells, 97, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(
            scaffold_name="custom", custom_sequence="ATCGA" * 19 + "AG", cluster_id=source()["cluster_id"]))
        if paired:
            editor.assign_staple_sequences()
        initial = source()
        before, _ = state.copy_for_persist()
        sequences = {s.id: s.sequence for s in before.strands}
        assert check_phase_miter(CheckMiter(**initial))["assignment"] == "adaptive"
        response = apply_phase_miter(ApplyMiter(**initial, position_bp=48, angle_deg=65,
                                               direction_deg=0, assignment="adaptive"))
        assert json.loads(response.body)["validation"]["passed"]
        result, _ = state.copy_for_persist()
        assert len(result.feature_log[-1].params["corrections"]) == len(cells)
        # Independent replay never reruns a numerical search.
        monkeypatch.setattr(phase_miter_fit, "_kernel", lambda: pytest.fail("repeated fit"))
        path = tmp_path / "__e2e__miter_sequence.nadoc"
        publish(result, path)
        reopened = Design.model_validate_json(path.read_bytes())
        assert audit(reopened)["status"] == "verified"
        for s in reopened.strands:
            if s.is_scaffold:
                continue
            if paired:
                def retained(d):
                    bases = sequences[s.id]
                    if d.direction.value == "FORWARD":
                        return bases[d.start_bp:d.end_bp+1]
                    return bases[96-d.start_bp:97-d.end_bp]
                expected = "".join(retained(d) for d in s.domains)
                assert s.sequence == expected
            else:
                assert not s.sequence
        model = build_atomistic_model(reopened)
        assert_miter_connections(reopened, model)
        assert atomistic_clash_report(model)["count"] == 0
        assert piercing_report(reopened, model=model)["ok"]


def test_contact_findings_are_advisory(monkeypatch):
    from backend.api import part_phase_miter_commands as miter

    original = miter.fit_sequences

    def report_contacts(design, body):
        fits, _ = original(design, body)
        return fits, [1, 2]

    monkeypatch.setattr(miter, "fit_sequences", report_contacts)
    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle([(0, 0)], 65, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(
            scaffold_name="custom", custom_sequence="ACGT"*16 + "A", cluster_id=source()["cluster_id"]))
        response = apply_phase_miter(ApplyMiter(**source(), position_bp=32, angle_deg=90,
                                               direction_deg=0, assignment="adaptive"))
        assert response.status_code == 201
        payload = json.loads(response.body)
        assert "viewport toggle" in payload["placement_warnings"][-1]
        assert payload["validation"]["passed"]
        assert len(payload["design"]["strands"]) == 2


@pytest.mark.parametrize("adaptive", [False, True])
def test_full_preview_and_feature_edit(tmp_path, monkeypatch, adaptive):
    from backend.api import part_phase_miter_commands as miter
    from backend.api.routes_corner import PreviewMiter, preview_phase_miter, edit_phase_miter

    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle([(0, 0), (0, 1)], 97, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        if adaptive:
            assign_scaffold_sequence_endpoint(_ScaffoldSeqBody(
                scaffold_name="custom", custom_sequence="ATCGA" * 19 + "AG", cluster_id=source()["cluster_id"]))
        original = source()
        args = dict(**original, position_bp=48, angle_deg=65, direction_deg=0)
        preview = json.loads(preview_phase_miter(PreviewMiter(**args)).body)
        assert source() == original
        assert preview["assignment"] == ("adaptive" if adaptive else "TT")
        assert len(preview["candidate"]["display_topology"]["strands"]) == 4
        body = ApplyMiter(**args, assignment=preview["assignment"], preview_token=preview["preview_token"])
        with pytest.raises(HTTPException, match="preview"):
            apply_phase_miter(body.model_copy(update={"angle_deg": 75}))
        applied = json.loads(apply_phase_miter(body).body)
        assert applied["nucleotides_compact"] == preview["candidate"]["nucleotides_compact"]
        before, rev = state.copy_for_persist()
        entry = before.feature_log[-1]
        args.update(expected_revision=rev, position_bp=49, angle_deg=75)
        edit = json.loads(preview_phase_miter(PreviewMiter(**args), entry.id).body)
        assert len(edit["guide_source"]["helices"]) == 2
        assert state.copy_for_persist() == (before, rev)
        monkeypatch.setattr(miter, "fit_sequences", lambda *_: pytest.fail("repeated fit"))
        request = ApplyMiter(**args, assignment=edit["assignment"], preview_token=edit["preview_token"])
        with pytest.raises(HTTPException, match="preview"):
            apply_phase_miter(request)
        payload = json.loads(edit_phase_miter(entry.id, request).body)
        assert payload["nucleotides_compact"] == edit["candidate"]["nucleotides_compact"]
        after, _ = state.copy_for_persist()
        assert [row.id for row in before.feature_log] == [row.id for row in after.feature_log]
        row = after.feature_log[-1]
        assert row.params["operation_id"] == entry.params["operation_id"]
        assert "75° at 49 bp" in row.label
        with pytest.raises(HTTPException, match="expired"):
            edit_phase_miter(entry.id, request)
        path = tmp_path / "__e2e__edited_miter.nadoc"
        publish(after, path)
        assert audit(Design.model_validate_json(path.read_bytes()))["status"] == "verified"
        assert state.undo()[0].feature_log[-1].params["angle_deg"] == 65


def test_edit_miter_replays_later_cluster_change_and_refuses_stale_commit(tmp_path):
    from backend.api.routes_corner import PreviewMiter, preview_phase_miter, edit_phase_miter

    with editor.scratch_session(LatticeType.SQUARE):
        editor.create_bundle([(0, 0), (1, 0)], 97, lattice=LatticeType.SQUARE, ligate_adjacent=False)
        args = dict(**source(), position_bp=48, angle_deg=70, direction_deg=0)
        apply_phase_miter(ApplyMiter(**args, assignment="TT"))
        doc, _ = state.copy_for_persist()
        feature_id = doc.feature_log[-1].id
        moving = doc.cluster_transforms[-1].id
        editor.rename_cluster(moving, "Outgoing")
        doc, args["expected_revision"] = state.copy_for_persist()
        assert doc.feature_log[-1].id != feature_id
        args.update(angle_deg=80)
        preview = json.loads(preview_phase_miter(PreviewMiter(**args), feature_id).body)
        assert preview["candidate"]["display_topology"]["cluster_transforms"][-1]["name"] == "Outgoing"
        editor.rename_cluster(moving, "Outgoing arm")
        with pytest.raises(HTTPException) as stale:
            edit_phase_miter(feature_id, ApplyMiter(**args, assignment="TT", preview_token=preview["preview_token"]))
        assert stale.value.status_code == 409
        latest, args["expected_revision"] = state.copy_for_persist()
        assert latest.cluster_transforms[-1].name == "Outgoing arm"
        preview = json.loads(preview_phase_miter(PreviewMiter(**args), feature_id).body)
        edit_phase_miter(feature_id, ApplyMiter(**args, assignment="TT", preview_token=preview["preview_token"]))
        edited, _ = state.copy_for_persist()
        assert edited.cluster_transforms[-1].name == "Outgoing arm"
        assert [e.id for e in edited.feature_log] == [e.id for e in latest.feature_log]
        path = tmp_path / "__e2e__edited_miter_suffix.nadoc"
        publish(edited, path)
        assert audit(Design.model_validate_json(path.read_bytes()))["status"] == "verified"


def test_superseded_http_preview_skips_native_work(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock
    from backend.api import routes_corner

    body = routes_corner.PreviewMiter(expected_design_id="part", expected_revision=0,
        cluster_id="c", position_bp=32, angle_deg=90, direction_deg=0)
    request = AsyncMock()
    request.is_disconnected.return_value = True
    monkeypatch.setattr(routes_corner, "preview_phase_miter", lambda *_: pytest.fail("started stale preview"))
    assert asyncio.run(routes_corner.request_phase_preview(request, body)).status_code == 204
