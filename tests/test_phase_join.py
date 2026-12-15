"""Variable-depth 8x8 square Join, exercising native creation and feature replay."""

import numpy as np
import pytest

from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.core.models import Design, LatticeType


def make_inputs(host=None, stem=None, stem_origin=10, *, host_bp=129, stem_bp=81):
    first = editor.create_bundle(
        list(np.ndindex(8, 8)) if host is None else host,
        host_bp,
        lattice=LatticeType.SQUARE,
        name="__e2e__crossbar",
        ligate_adjacent=False,
    )
    result = editor.extrude_segment(
        [
            (row + stem_origin, col)
            for row, col in (np.ndindex(8, 8) if stem is None else stem)
        ],
        stem_bp,
        0,
        ligate_adjacent=False,
        separate_fresh_extrusions=False,
    )
    original = {h.id for h in first.helices}
    return editor.add_cluster(
        "Stem", [h.id for h in result.helices if h.id not in original], log=True
    )


def settings(source, **updates):
    from backend.core.phase_join import PhaseJoinRequest

    host, stem = source.cluster_transforms
    return PhaseJoinRequest.model_validate(
        dict(
            method="phase_join",
            side_face="row+",
            end_face="start",
            attachment_bp=64,
            corner_depth=4,
            intersection_angle_deg=90,
            fixed_cluster_id=host.id,
            moving_cluster_id=stem.id,
            expected_design_id=source.id,
            expected_revision=state.revision(),
        )
        | updates
    )


@pytest.fixture
def source():
    token = _skip_geometry.set(True)
    try:
        with editor.scratch_session(LatticeType.SQUARE):
            yield make_inputs()
    finally:
        _skip_geometry.reset(token)


def test_scope_and_direction(source):
    from backend.core.phase_join import registration

    for face in ("row-", "row+", "column-", "column+"):
        for end in ("start", "end"):
            plan = registration(source, settings(source, side_face=face, end_face=end))
            assert len(plan.pairs) == 64
            assert len({a.id for a, *_ in plan.pairs}) == 32
            assert len({b.id for a, b, *_ in plan.pairs}) == 64
            for a, b, side, *_ in plan.pairs:
                assert (a.direction == b.direction) == (side == plan.stem_sign)
            for depth in (1, 2, 3):
                from backend.core.phase_join_residual import schedule

                partial = registration(
                    source,
                    settings(source, side_face=face, end_face=end, corner_depth=depth),
                )
                turns, cuts = schedule(partial, 64)
                assert len(turns) == len(cuts) == 8 * (4 - depth)
                assert len(partial.pairs) == 16 * depth
                assert len(partial.through) == 8
                assert len(partial.core) == 2 * len(turns)
    for invalid in (
        {"corner_depth": 0},
        {"quarter_turns": 4},
        {"intersection_angle_deg": 4.99},
        {"intersection_angle_deg": 175.01},
        {"intersection_angle_deg": float("nan")},
    ):
        with pytest.raises(ValueError):
            settings(source, **invalid)
    with pytest.raises(ValueError, match="matching ports"):
        registration(source, settings(source, corner_depth=5))
    with pytest.raises(ValueError, match="length|attachment"):
        registration(source, settings(source, attachment_bp=5))
    with pytest.raises(ValueError, match="distinct"):
        registration(
            source, settings(source, moving_cluster_id=source.cluster_transforms[0].id)
        )


def test_native_preview_apply_and_replay(source):
    from backend.api.routes_cluster_join import apply, preview
    from backend.core.backbone_continuations import backbone_continuation_edges
    from backend.core.loop_skip_calculator import (
        apply_loop_skips,
        forbidden_loop_skip_bps,
    )
    from backend.core.models import LoopSkip
    from backend.core.phase_miter import tail_sites
    from fastapi import HTTPException
    from scripts.agent_structure_guard import audit

    body = settings(source)
    before = source.model_dump_json()
    report = preview(body)
    assert report["valid"], report.get("errors")
    assert report["native_preview"]["nucleotides_compact"]
    assert len(report["cuts"]) == 64 and len(report["bridges"]) == 128
    regions = report["native_preview"]["miter_regions"]
    assert len(regions) == 128 and list(regions.values()).count([False]) == 32
    assert state.get_or_404().model_dump_json() == before
    with pytest.raises(HTTPException) as exc:
        apply(settings(source, attachment_bp=65, preview_token=report["preview_token"]))
    assert exc.value.status_code == 409
    token = _skip_geometry.set(False)
    try:
        committed = apply(settings(source, preview_token=report["preview_token"]))
    finally:
        _skip_geometry.reset(token)
    assert (
        committed["nucleotides_compact"]
        == report["native_preview"]["nucleotides_compact"]
    )
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.feature_log[-1].params["method"] == "phase_join"
    assert len(saved.helices) == 128 and len(saved.strands) == 192
    assert [h.id for h in saved.helices] == [h.id for h in source.helices]
    assert sum(bool(h.phase_miter_right) for h in saved.helices) == 32
    assert not report["arm_origins"]
    assert len(backbone_continuation_edges(saved)) == 128
    assert not saved.forced_ligations and not saved.crossovers
    forbidden = forbidden_loop_skip_bps(saved)
    for h in saved.helices:
        if h.phase_miter:
            moving, lo, hi, *second = regions[h.id]
            assert moving == h.phase_miter.moving
            assert h.bp_start <= lo < hi < h.bp_start + h.length_bp
            if moving:
                assert not second
                assert lo == h.bp_start or hi == h.bp_start + h.length_bp - 1
            else:
                assert (
                    len(second) == 2
                    and h.bp_start <= second[0] < second[1] < h.bp_start + h.length_bp
                )
                for a, b in ((lo, hi), second):
                    assert set(range(a, b + 1)) <= forbidden[h.id]
                    with pytest.raises(ValueError, match="fitted miter port"):
                        apply_loop_skips(saved, {h.id: [LoopSkip(bp_index=a, delta=1)]})
    assert len(tail_sites(saved)) == sum(
        item["extra_bases"] for item in report["bridges"]
    )
    for role in [False, True]:
        assert (
            sum(s.is_scaffold == role and len(s.domains) == 2 for s in saved.strands)
            == 64
        )
    assert audit(saved)["status"] == "verified"

    from backend.api.part_phase_join import replay

    params = saved.feature_log[-1].params
    assert params["phase_join_version"] == 5
    legacy, details = replay(source, params | {"phase_join_version": 1})
    origins = details["arm_origins"]
    assert len(legacy.helices) == 160 and len(origins) == 32

    # Legacy playback must retain the old identities. Only the identity
    # of the extra crossbar arm changes in a newly authored Join.
    def domains(design, aliases):
        return [
            (
                s.id,
                s.is_scaffold,
                [
                    (
                        aliases.get(d.helix_id, d.helix_id),
                        d.start_bp,
                        d.end_bp,
                        d.direction,
                    )
                    for d in s.domains
                ],
            )
            for s in design.strands
        ]

    assert domains(legacy, origins) == domains(saved, {})
    old_sites = tail_sites(legacy)
    new_sites = tail_sites(saved)
    assert len(old_sites) == len(new_sites)
    for (hid, bp, direction), (xyz, _) in old_sites.items():
        site = new_sites[origins.get(hid, hid), bp, direction]
        np.testing.assert_allclose(site[0], xyz, atol=1e-10, rtol=0)

    for changed in (dict(transfers=[]), dict(roll_deg=-90), dict(table_sha256="")):
        with pytest.raises(ValueError):
            replay(source, params | changed)


@pytest.mark.slow
def test_all_square_attachment_phases(source):
    from backend.api.routes_cluster_join import preview

    for bp in range(64, 96):
        report = preview(settings(source, attachment_bp=bp))
        assert report["valid"], (bp, report.get("errors"))
        assert len({cut["shaft_helix_id"] for cut in report["cuts"]}) == 64
        assert len({cut["host_helix_id"] for cut in report["cuts"]}) == 32
        for side in ("left", "right"):
            for role in ("scaffold", "staple"):
                assert (
                    sum(
                        bridge["side"] == side and bridge["strand_kind"] == role
                        for bridge in report["bridges"]
                    )
                    == 32
                )


def verify_atoms(saved):
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_clash_display import atomistic_clash_report
    from backend.core.ring_piercing import piercing_report
    from backend.core.backbone_continuations import backbone_continuation_edges

    model = build_atomistic_model(saved)
    bonds = set(model.bonds)
    atoms = {
        (a.helix_id, a.bp_index, a.direction, a.name): a
        for a in model.atoms
        if a.name in ("P", "O3'")
    }
    lengths = []
    for first, second in backbone_continuation_edges(saved):
        a, b = atoms[(*first, "O3'")], atoms[(*second, "P")]
        assert (a.serial, b.serial) in bonds and a.strand_id == b.strand_id
        lengths.append(np.linalg.norm([a.x - b.x, a.y - b.y, a.z - b.z]))
    assert len(lengths) == sum(len(h.miter_lanes) for h in saved.helices)
    links = {link.id for link in saved.forced_ligations}
    if links:
        attachments = []
        for i, j in bonds:
            a, b = model.atoms[i], model.atoms[j]
            if a.crossover_id not in links and b.crossover_id not in links:
                continue
            if {a.name, b.name} == {"O3'", "P"}:
                attachments.append(np.linalg.norm([a.x - b.x, a.y - b.y, a.z - b.z]))
        assert len(attachments) == sum(
            len(link.extra_bases) + 1 for link in saved.forced_ligations
        )
        lengths.extend(attachments)
    np.testing.assert_allclose(lengths, 0.1607, rtol=0, atol=1e-8)
    clashes = atomistic_clash_report(model)
    assert clashes["count"] == 0, clashes["clashes"][:1]
    piercing = piercing_report(saved, model=model)
    assert piercing["n_pierced"] == 0, piercing["pierced"][:1]
    return dict(
        atoms=len(model.atoms),
        bonds=len(bonds),
        bridge_bonds=len(lengths),
        clashes=clashes["count"],
        piercings=piercing["n_pierced"],
        max_error=float(max(abs(v - 0.1607) for v in lengths)),
    )


@pytest.mark.slow
@pytest.mark.parametrize("face,end,bp", [("row+", "start", 64), ("column-", "end", 65)])
def test_complete_native_joins(source, face, end, bp):
    from backend.api.routes_cluster_join import apply, preview

    body = settings(source, side_face=face, end_face=end, attachment_bp=bp)
    report = preview(body)
    assert report["valid"], report.get("errors")
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    print(verify_atoms(saved))


def inspect_residual(design):
    """Regression input only. Check the review trigger and independently replay the part."""
    from scripts.agent_bond_review import bond_report
    from scripts.agent_structure_guard_worker import bounded_audit
    from backend.core.topology_integrity import forced_edge

    report = bond_report(design)["report"]
    assert report["geometry"]["complete"]
    assert report["reason_codes"] == ["FORCED_JUNCTION_FRACTION_GT_20_PERCENT"]
    assert report["counts"]["unmatched_forced_records"] == 0
    stem = set(design.cluster_transforms[1].helix_ids)
    for link in design.forced_ligations:
        a, b = forced_edge(link)
        assert (a[0] in stem) != (b[0] in stem)
        assert link.phase_join_steps
    print(report["counts"], report["ratios"], report["geometry"]["long_all"])
    return bounded_audit(design, document=True)


@pytest.mark.parametrize("depth", [2, 1, 3])
def test_residual_preview_replay_and_complete_scaffold(source, depth, monkeypatch):
    from backend.api.routes_cluster_join import apply, preview
    from backend.api.part_phase_join import replay
    from backend.api.routes_scaffold_routing import (
        preview_auto_scaffold,
        auto_scaffold_seamed_endpoint,
        RoutingConfirmation,
    )
    from backend.core import phase_join_ik
    from backend.core.phase_join import registration
    from backend.core.phase_join_insert import rebuild
    from backend.core.topology_integrity import (
        junction_errors,
        occupancy_errors,
        forced_edge,
    )
    from backend.core.scaffold_invariants import scaffold_routing_invariants

    body = settings(source, corner_depth=depth)
    plan = registration(source, body)
    before = source.model_dump_json()
    report = preview(body)
    assert report["valid"], report.get("errors")
    assert source.model_dump_json() == before
    count = 16 * (4 - depth)
    assert report["stem_returns"] == count // 2
    assert report["residual_staples"] == count
    packet = report["native_preview"]
    assert len(packet["seam_inserts"]) == count
    assert sum(region == [True] for region in packet["miter_regions"].values()) == count
    monkeypatch.setattr(
        phase_join_ik, "solve", lambda *args: pytest.fail("Unexpected refit")
    )
    token = _skip_geometry.set(False)
    try:
        response = apply(
            body.model_copy(update={"preview_token": report["preview_token"]})
        )
    finally:
        _skip_geometry.reset(token)
    assert response["nucleotides_compact"] == packet["nucleotides_compact"]
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert len(saved.crossovers) == count // 2
    assert saved.feature_log[-1].params["phase_join_version"] == 6
    assert len({k.id for k in saved.forced_ligations}) == count
    assert len(saved.forced_ligations) == count
    assert all(k.phase_join_steps for k in saved.forced_ligations)
    assert not (junction_errors(saved) or occupancy_errors(saved))
    assert not scaffold_routing_invariants(saved, require_seams=False)
    assert inspect_residual(saved)["status"] == "verified"
    stem = set(plan.stem.helix_ids)
    cut = {a.id for a, *_ in plan.pairs}
    through = [s for s in source.scaffolds() if s.domains[0].helix_id not in stem | cut]
    assert len(through) == 64 - depth * 8 and all(
        s in saved.scaffolds() for s in through
    )
    assert all(
        x.half_a.helix_id in stem and x.half_b.helix_id in stem
        for x in saved.crossovers
    )
    rebuild(saved, saved.forced_ligations, verify=True)
    params = saved.feature_log[-1].params
    with pytest.raises(ValueError, match="residual"):
        replay(source, params | {"staple_rotations": []})
    with pytest.raises(ValueError, match="residual"):
        replay(
            source,
            params
            | {
                "staple_rotations": [
                    [[0] * 6] * len(k.extra_bases) for k in saved.forced_ligations
                ]
            },
        )

    confirm = preview_auto_scaffold("seamed")["confirmation"]
    auto_scaffold_seamed_endpoint(RoutingConfirmation(**confirm))
    routed = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert len(routed.scaffolds()) == 1
    assert routed.forced_ligations == saved.forced_ligations
    assert all(x in routed.crossovers for x in saved.crossovers)
    assert all(s in routed.strands for s in saved.strands if not s.is_scaffold)
    assert not (
        junction_errors(routed)
        or occupancy_errors(routed)
        or scaffold_routing_invariants(routed, require_seams=True)
    )
    for link in routed.forced_ligations:
        hid, bp, _ = next(k for k in forced_edge(link) if k[0] not in stem)
        assert all(
            abs(half.index - bp) > 16
            for xo in routed.crossovers
            for half in (xo.half_a, xo.half_b)
            if half.helix_id == hid
        )
    rebuild(routed, routed.forced_ligations, verify=True)
    assert inspect_residual(routed)["status"] == "verified"


@pytest.mark.slow
def test_native_residual_bonds_and_contacts(source):
    from backend.api.routes_cluster_join import apply, preview

    body = settings(source, corner_depth=2)
    report = preview(body)
    assert report["valid"], report.get("errors")
    apply(body.model_copy(update={"preview_token": report["preview_token"]}))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert verify_atoms(saved)["bridge_bonds"] == 64 + 292
