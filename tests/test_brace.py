"""Brace tests use real authoring commands in a detached part session."""

import numpy as np
import pytest
from backend.api import headless_build as editor, state
from backend.api.doc_context import _skip_geometry
from backend.api.routes_corner import ApplyMiter, apply_phase_miter
from backend.core.brace import BraceRequest, registration
from backend.core.models import LatticeType


def source(kind, size=4, lattice=LatticeType.SQUARE, offset=20, second_rows=None):
    cells = list(np.ndindex(size, size))
    first = editor.create_bundle(
        cells,
        321 if kind == "A" else 161,
        lattice=lattice,
        name="__e2e__Brace",
        ligate_adjacent=False,
    )
    if kind == "A":
        apply_phase_miter(
            ApplyMiter(
                expected_design_id=first.id,
                expected_revision=state.revision(),
                cluster_id=first.cluster_transforms[0].id,
                position_bp=160,
                angle_deg=90,
                direction_deg=0,
                assignment="TT",
            )
        )
    else:
        result = editor.extrude_segment(
            [(r + offset, c) for r, c in np.ndindex(second_rows or size, size)],
            161,
            0,
            ligate_adjacent=False,
            separate_fresh_extrusions=False,
        )
        orig = {h.id for h in first.helices}
        editor.add_cluster(
            "Beam 2", [h.id for h in result.helices if h.id not in orig], log=True
        )
    return state.get_or_404()


def request(d, kind, size=4):
    front, back = (
        ("hc-6", "hc-0")
        if d.lattice_type == LatticeType.HONEYCOMB
        else ("row+", "row-")
    )
    return BraceRequest(
        method="brace",
        expected_design_id=d.id,
        expected_revision=state.revision(),
        sites=[
            dict(
                cluster_id=c.id,
                side_face=front if i == 0 or kind == "A" else back,
                attachment_bp=240 if i == 1 and kind == "A" else 80,
            )
            for i, c in enumerate(d.cluster_transforms)
        ],
        cells=[list(c) for c in np.ndindex(size, size)],
    )


@pytest.fixture
def session(request):
    lattice = getattr(request, "param", LatticeType.SQUARE)
    t = _skip_geometry.set(True)
    try:
        with editor.scratch_session(lattice):
            yield lattice
    finally:
        _skip_geometry.reset(t)


@pytest.mark.parametrize("kind", ["H", "A"])
def test_axes(session, kind):
    from backend.core.phase_join import _pose
    from scipy.spatial.transform import Rotation

    d = source(kind)
    r = request(d, kind)
    mode, gap, stock, ends = registration(d, r, "test")
    assert mode == kind
    poses = [_pose(p)[0] for _, _, p in ends]

    def affine(c):
        R = Rotation.from_quat(c.rotation).as_matrix()
        return np.column_stack((R, c.pivot + np.array(c.translation) - R @ c.pivot))

    np.testing.assert_allclose(affine(poses[0]), affine(poses[1]), atol=1e-8)


@pytest.mark.parametrize("kind", ["H", "A"])
@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_preview_apply(session, kind, monkeypatch):
    from backend.api.routes_cluster_join import preview, apply
    from backend.core.models import Design
    from scripts.agent_structure_guard import audit

    d = source(kind, lattice=session)
    r = request(d, kind)
    p = preview(r)
    assert p["valid"], p["errors"]
    assert state.get_or_404() == d

    # Neither Apply nor independent replay should run a fresh optimization.
    def unexpected_search(*args, **kwargs):
        pytest.fail("Brace discarded the selected solution")

    monkeypatch.setattr("backend.api.part_brace.search", unexpected_search)
    monkeypatch.setattr("backend.core.brace._options", unexpected_search)
    token = _skip_geometry.set(False)
    try:
        resp = apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    finally:
        _skip_geometry.reset(token)
    assert resp["nucleotides_compact"] == p["native_preview"]["nucleotides_compact"]
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert saved.feature_log[-1].params["method"] == "brace"
    assert len(saved.cluster_transforms) == 3
    brace = saved.cluster_transforms[-1]
    names = {c.name for c in d.cluster_transforms}
    assert brace.name == next(
        n for n in ("Cluster 1", "Cluster 2", "Cluster 3") if n not in names
    )
    assert (
        not brace.is_default and not brace.auto_created and not brace.parent_cluster_id
    )
    assert (
        brace.model_dump(mode="json")
        == saved.feature_log[-1].params["solution"]["transform"]
    )
    added = {h.id for h in saved.helices} - {h.id for h in d.helices}
    assert len(added) == len(r.cells)
    assert set(brace.helix_ids) == added
    assert all(added.isdisjoint(c.helix_ids) for c in saved.cluster_transforms[:-1])
    audit(saved)
    # Bend/Twist inventory visits every helix, including ordinary beams with
    # empty port tuples. Remapping must preserve both ports and their order.
    from backend.core.part_scope_references import referenced_resources, remap_design

    assert any(h.brace_ports for h in saved.helices)
    for helix in saved.helices:
        referenced_resources(helix)
    assert remap_design(saved, {}).helices == saved.helices
    from backend.core.backbone_continuations import backbone_continuation_edges
    from backend.core.phase_miter import tail_sites
    from backend.core.topology_integrity import junction_errors, occupancy_errors

    assert not occupancy_errors(saved)
    assert not junction_errors(saved)
    current = tail_sites(saved)
    for key, (xyz, code) in tail_sites(d).items():
        # Existing apex residues must survive the two new fits exactly.
        assert current[key][1] == code
        np.testing.assert_array_equal(current[key][0], xyz)

    assert saved.cluster_transforms[0] == d.cluster_transforms[0]
    if kind == "A":
        assert saved.cluster_transforms[1] == d.cluster_transforms[1]
    else:
        assert p["moving_transform"] == saved.cluster_transforms[1].model_dump(
            mode="json"
        )
    assert backbone_continuation_edges(d) <= backbone_continuation_edges(saved)
    assert (
        len(backbone_continuation_edges(saved))
        == len(backbone_continuation_edges(d)) + 64
    )
    assert bool(p["nicks"]) == (kind == "A")
    assert p["nicks"] == saved.feature_log[-1].params["solution"]["nicks"]
    for cut in p["nicks"]:
        assert cut["helix_id"] in saved.cluster_transforms[-1].helix_ids
        assert abs(cut["five_prime_bp"] - cut["three_prime_bp"]) == 1
        s = next(
            s
            for s in saved.strands
            if s.domains[0].helix_id == cut["helix_id"]
            and s.domains[0].direction.value == cut["direction"]
            and s.domains[0].start_bp == cut["five_prime_bp"]
        )
        assert s.domains[-1].end_bp == cut["three_prime_bp"]
        assert (
            abs(
                abs(s.domains[0].start_bp - s.domains[0].end_bp)
                - abs(s.domains[-1].start_bp - s.domains[-1].end_bp)
            )
            <= 1
        )


def test_unequal_oblique_beams(session):
    from backend.api.routes_cluster_join import preview, apply
    from backend.api.part_brace import replay
    from scripts.agent_structure_guard import audit

    d = source("H", second_rows=6)
    r = request(d, "H")
    r.sites[1].attachment_bp = 92
    r.sites[0].angle_deg = 80
    r.sites[1].angle_deg = 100
    p = preview(r)
    assert p["valid"], p["errors"]
    angles = [e["intersection_angle_deg"] for e in p["ends"]]
    assert angles[0] < 90 < angles[1]
    assert sum(angles) == pytest.approx(180)
    apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = state.get_or_404()
    assert len(saved.cluster_transforms[-1].helix_ids) == 16
    audit(saved)
    params = saved.feature_log[-1].model_dump(mode="json")["params"]
    params["solution"]["stock_bp"] += 1
    with pytest.raises(ValueError, match="register"):
        replay(d, params)
    params["transfers"][1].pop("transfers")
    with pytest.raises(ValueError, match="transfers"):
        replay(d, params)


@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_reverse_miter_selection(session):
    from backend.api.routes_cluster_join import preview

    d = source("A", lattice=session)
    r = request(d, "A")
    r.sites.reverse()
    p = preview(r)
    assert p["valid"], p["errors"]
    assert p["case"] == "A"
    assert p["nicks"]
    assert p["ends"][0]["attachment_bp"] == 240
    assert state.get_or_404() == d


def test_insufficient_clearance(session):
    from backend.api.routes_cluster_join import preview

    d = source("H", offset=4)
    p = preview(request(d, "H"))
    assert not p["valid"]
    assert "gap" in p["errors"][0]
    assert "preview_token" not in p
    assert state.get_or_404() == d


@pytest.mark.slow
@pytest.mark.parametrize("kind", ["H", "A"])
def test_chemistry(session, kind):
    from backend.api.routes_cluster_join import preview, apply
    from tests.test_phase_join import verify_atoms

    d = source(kind)
    r = request(d, kind)
    p = preview(r)
    assert p["valid"], p["errors"]
    apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    verify_atoms(state.get_or_404())


def test_stale_and_incompatible(session):
    from fastapi import HTTPException
    from backend.api.routes_cluster_join import preview, apply
    from backend.api.part_brace import replay

    d = source("H")
    r = request(d, "H")
    p = preview(r)
    assert p["valid"]
    r.sites[0].attachment_bp += 1
    with pytest.raises(HTTPException) as exc:
        apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    assert exc.value.status_code == 409
    r.sites[0].attachment_bp = 0
    assert not preview(r)["valid"]
    r.sites[0].cluster_id = r.sites[1].cluster_id
    assert not preview(r)["valid"]
    with pytest.raises(ValueError, match="library"):
        replay(d, {"brace_version": 1, "table_sha256": "invalid"})
    assert state.get_or_404() == d


def test_move_first_selected_frame(session):
    from backend.api.routes_cluster_join import preview, apply
    from backend.core.models import Design
    from scipy.spatial.transform import Rotation
    from scripts.agent_structure_guard import audit
    from fastapi import HTTPException

    d = source("H")
    r = request(d, "H")
    r.sites.reverse()
    r.sites[1].side_face = "column+"
    r.sites[0].angle_deg = 75
    r.sites[1].angle_deg = 110
    r.length_bp = 172
    drag = r.model_copy(update={"drag_preview": True})
    m = preview(drag)
    assert m["valid"] and m["provisional"] and not m["preview_token"]
    assert sum(c[0] for c in m["cylinders"]) == 16
    p = preview(r)
    assert p["valid"], p["errors"]
    assert p["stock_bp"] == 172 and state.get_or_404() == d
    for changed in (drag, r.model_copy(update=dict(length_bp=171))):
        with pytest.raises(HTTPException) as exc:
            apply(changed.model_copy(update=dict(preview_token=p["preview_token"])))
        assert exc.value.status_code == 409
    apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    audit(saved)
    moving, fixed, brace = saved.cluster_transforms
    assert fixed == d.cluster_transforms[1]
    assert moving.id == d.cluster_transforms[0].id
    assert moving.rotation != d.cluster_transforms[0].rotation
    assert saved.feature_log[-1].params["solution"][
        "moving_transform"
    ] == moving.model_dump(mode="json")

    def axis(c):
        return Rotation.from_quat(c.rotation).as_matrix()[:, 2]

    u = axis(brace)
    assert np.degrees(np.arccos(axis(fixed) @ u)) == pytest.approx(75)
    assert np.degrees(np.arccos(axis(moving) @ -u)) == pytest.approx(110)
    for i, c in enumerate((fixed, moving)):
        xyz = np.array(m["cylinders"][16 * (1 - i)][1])
        h = d.find_helix(c.helix_ids[0])
        v = h.axis_start
        np.testing.assert_allclose(
            xyz,
            Rotation.from_quat(c.rotation).apply(np.array([v.x, v.y, v.z]) - c.pivot)
            + c.pivot
            + c.translation,
            atol=1e-9,
        )


def test_connected_arms_reject_pose_override(session):
    from backend.api.routes_cluster_join import preview

    d = source("A")
    r = request(d, "A")
    r.length_bp = 140
    assert not preview(r)["valid"]
    r.length_bp = None
    r.sites[1].angle_deg = 90
    assert not preview(r)["valid"]
    r.sites[1].angle_deg = None
    r.sites[0].quarter_turns = 2
    assert not preview(r)["valid"]
    assert state.get_or_404() == d


def test_length_displaces_only_the_moving_host_along_the_brace(session):
    from scipy.spatial.transform import Rotation
    from backend.api.routes_cluster_join import preview, apply
    from backend.core.phase_miter import RISE
    from scripts.agent_structure_guard import audit

    d = source("H")
    d = editor.transform_cluster(
        d.cluster_transforms[0].id,
        translation=[-4, 8, 2],
        pivot=[0, 2, 9],
        rotation=Rotation.from_euler("xz", [31, 47], degrees=True).as_quat(),
        log=True,
    )
    r = request(d, "H")
    r.sites[1].side_face = "row+"
    r.length_bp = 145
    short = preview(r)
    assert short["valid"], short["errors"]
    r.length_bp += 20
    long = preview(r)
    assert long["valid"], long["errors"]
    a, b = short["moving_transform"], long["moving_transform"]
    assert a["rotation"] == b["rotation"]
    axis = Rotation.from_quat(d.cluster_transforms[0].rotation).apply([0, 1, 0])
    np.testing.assert_allclose(
        np.array(b["translation"]) - a["translation"], 20 * RISE * axis, atol=1e-8
    )
    apply(r.model_copy(update=dict(preview_token=long["preview_token"])))
    saved = state.get_or_404()
    assert saved.cluster_transforms[0] == d.cluster_transforms[0]
    audit(saved)


@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
@pytest.mark.parametrize("kind", ["H", "A"])
def test_independent_depths(session, kind):
    import copy
    from backend.api.routes_cluster_join import preview, apply
    from backend.api.part_brace import replay
    from backend.core.design_bond_review import review_design_bonds
    from backend.core.models import Design
    from experiments.recorded_review_process import verify
    from fastapi import HTTPException

    d = source(kind, lattice=session)
    r = request(d, kind)
    step = 0.5 if session == LatticeType.HONEYCOMB else 1
    r.sites[0].corner_depth = step
    r.sites[1].corner_depth = 2
    p = preview(r)
    assert p["valid"], p["errors"]
    assert [e["corner_depth"] for e in p["ends"]] == [step, 2]
    r.sites[1].corner_depth = step
    with pytest.raises(HTTPException):
        apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    r.sites[0].corner_depth = None
    p = preview(r)
    assert p["valid"], p["errors"]
    assert [e["corner_depth"] for e in p["ends"]] == [2, step]
    apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    # The shallow end leaves a core. Only its straight-interface staples
    # should account for the forced connections in this fixture.
    assert p["ends"][0]["residual_staples"] == 0
    assert p["ends"][1]["residual_staples"] == len(saved.forced_ligations) > 0
    report = review_design_bonds(saved)
    assert report["counts"]["unmatched_forced_records"] == 0
    assert report["geometry"]["complete"] and not report["geometry"]["long_all"]
    assert report["reason_codes"] == ["FORCED_JUNCTION_FRACTION_GT_20_PERCENT"]
    assert verify(saved)["status"] == "verified"
    params = copy.deepcopy(saved.feature_log[-1].params)
    params["sites"][1]["corner_depth"] = 2
    with pytest.raises(ValueError, match="recorded Brace registration"):
        replay(d, params)


@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_unsupported_depth_has_no_preview_token(session):
    from backend.api.routes_cluster_join import preview

    d = source("H", lattice=session)
    r = request(d, "H")
    for depth in [3] if session == LatticeType.HONEYCOMB else [0.5, 3]:
        r.sites[1].corner_depth = depth
        p = preview(r)
        assert not p["valid"] and not p.get("preview_token")
        assert "Face 2" in p["errors"][0] and "depth" in p["errors"][0].lower()
    assert state.get_or_404() == d


@pytest.mark.parametrize("session", [LatticeType.HONEYCOMB], indirect=True)
def test_honeycomb_half_layer_roll_screen(session):
    from backend.api.routes_cluster_join import preview

    d = source("H", lattice=session)
    r = request(d, "H")
    r.sites[0].corner_depth = 1.5
    r.sites[1].corner_depth = 0.5
    r.drag_preview = True
    fit = preview(r)
    assert fit["valid"], fit["errors"]
    assert [s["allowed"] for s in fit["rotations"]] == [[2], [2]]
    for i in (0, 1):
        r.sites[i].quarter_turns = 0
        for drag in (True, False):
            bad = preview(r.model_copy(update=dict(drag_preview=drag)))
            assert not bad["valid"] and not bad.get("preview_token")
            assert f"Join {i + 1}" in bad["errors"][0]
        r.sites[i].quarter_turns = 2
    assert state.get_or_404() == d


def test_roll_screen_and_replay(session):
    from backend.api.routes_cluster_join import preview, apply
    from backend.api.part_brace import replay
    from backend.core.models import Design
    from scipy.spatial.transform import Rotation
    from scripts.agent_structure_guard import audit

    d = source("H")
    r = request(d, "H")
    r.sites[1].side_face = "column+"
    r.drag_preview = True
    auto = preview(r)
    assert [s["allowed"] for s in auto["rotations"]] == [[0, 2], [1, 3]]
    assert [s["selected"] for s in auto["rotations"]] == [0, 3]
    assert len(auto["stock_matrix"]) == 16
    for first, second, conflicts in [(1, 0, [1, 2]), (1, 1, [1]), (2, 0, [2])]:
        r.sites[0].quarter_turns = first
        r.sites[1].quarter_turns = second
        for drag in (True, False):
            p = preview(r.model_copy(update=dict(drag_preview=drag)))
            assert not p["valid"] and not p.get("preview_token")
            assert all(
                f"Join {n} · 5′–5′ or 3′–3′" in p["errors"][0] for n in conflicts
            )
    assert state.get_or_404() == d

    def matrices():
        _, _, _, ends = registration(d, r, "test")
        return [
            ends[0][2].rotation,
            Rotation.from_quat(ends[1][2].host.rotation).as_matrix(),
        ]

    r.sites[0].quarter_turns = r.sites[1].quarter_turns = None
    stock0, host0 = matrices()
    r.sites[0].quarter_turns = 2
    stock1, host1 = matrices()
    assert not np.allclose(stock0, stock1)
    np.testing.assert_allclose(stock0.T @ host0, stock1.T @ host1, atol=1e-9)
    r.sites[1].quarter_turns = 1
    stock2, host2 = matrices()
    np.testing.assert_allclose(stock2, stock1)
    assert not np.allclose(host2, host1)
    r.drag_preview = False
    p = preview(r)
    assert p["valid"], p["errors"]
    assert [s["selected"] for s in p["rotations"]] == [2, 1]
    apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    audit(saved)
    params = saved.feature_log[-1].params
    assert [s["quarter_turns"] for s in params["sites"]] == [2, 1]
    import copy

    altered = copy.deepcopy(params)
    altered["sites"][1]["quarter_turns"] = 3
    with pytest.raises(ValueError, match="recorded Brace registration"):
        replay(d, altered)


def test_painted_section_screens_both_ends_and_uses_current_frame(session):
    from backend.api.routes_cluster_join import preview

    d = source("H")
    r = request(d, "H")
    r.drag_preview = True
    r.cells = [[0, 0]]
    incomplete = preview(r)
    assert not incomplete["valid"] and not incomplete.get("preview_token")
    assert [s["allowed"] for s in incomplete["rotations"]] == [[], []]
    r.cells = [list(cell) for cell in np.ndindex(2, 2)]
    motion = preview(r)
    assert motion["valid"], motion.get("errors")
    matrix = np.array(motion["stock_matrix"]).reshape(4, 4).T
    from backend.core.lattice import square_position
    from backend.core.phase_miter import RISE

    axes = [c for c in motion["cylinders"] if c[0] == 1]
    for cell, (_, start, end) in zip(r.cells, axes, strict=True):
        xy = square_position(*cell)
        for z, point in [(0, start), (RISE * motion["stock_bp"], end)]:
            np.testing.assert_allclose(matrix @ [*xy, z, 1], [*point, 1], atol=1e-9)
    assert state.get_or_404() == d


@pytest.mark.parametrize("kind", ["H", "A"])
@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_brace_history_lifecycle(session, kind):
    from backend.api import routes_cluster_join as join
    from backend.api.crud import delete_feature, revert_to_before_feature
    from backend.core.models import Design
    from scripts.agent_structure_guard import audit
    from fastapi import HTTPException

    original = source(kind, lattice=session)
    idx = len(original.feature_log)
    body = request(original, kind)
    step = 0.5 if session == LatticeType.HONEYCOMB else 1
    body.sites[0].corner_depth = 2
    body.sites[1].corner_depth = 2 - step
    token = join.preview(body)["preview_token"]
    join.apply(body.model_copy(update=dict(preview_token=token)))
    row = state.get_or_404().feature_log[-1]
    following = editor.rename_cluster(
        original.cluster_transforms[0].id, "Later"
    ).feature_log[-1]
    state.load_design(Design.model_validate_json(state.get_or_404().model_dump_json()))
    before = state.get_or_404().model_dump_json()
    ctx = join.edit_context(row.id)
    assert len(ctx["faces"]["brace_source"]["cluster_transforms"]) == 2
    assert ctx["inputs"]["method"] == "brace"
    assert ctx["inputs"]["cells"] == body.cells
    edit = BraceRequest(
        **ctx["inputs"],
        expected_design_id=ctx["design_id"],
        expected_revision=ctx["revision"],
    )
    assert [site.corner_depth for site in edit.sites] == [2, 2 - step]
    # Restore full flank coverage for the edited footprint and audit it.
    edit.sites[0].corner_depth = 2 if kind == "A" else 1
    edit.sites[1].corner_depth = None
    if kind == "A":
        assert [
            (c["apex_bp"], c["away_from_apex"]) for c in ctx["faces"]["clusters"]
        ] == [(160, -1), (160, 1)]
        edit.sites[0].attachment_bp = 78
        edit.sites[1].attachment_bp = 242
    else:
        edit.length_bp = 165
        edit.sites[0].angle_deg = 75
        edit.sites[0].attachment_bp = 81
        edit.cells = [list(cell) for cell in np.ndindex(2, 2)]
    drag = join.edit_preview(row.id, edit.model_copy(update=dict(drag_preview=True)))
    assert drag["valid"] and not drag["preview_token"]
    p = join.edit_preview(row.id, edit)
    assert p["valid"], p["errors"]
    assert state.get_or_404().model_dump_json() == before
    update = edit.model_copy(update=dict(preview_token=p["preview_token"]))
    with pytest.raises(HTTPException):
        join.edit_apply(row.id, update.model_copy(update=dict(length_bp=164)))
    render = _skip_geometry.set(False)
    try:
        reply = join.edit_apply(row.id, update)
    finally:
        _skip_geometry.reset(render)
    saved = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert [e.id for e in saved.feature_log[idx:]] == [row.id, following.id]
    assert saved.cluster_transforms[0].name == "Later"
    changed = saved.feature_log[idx]
    original_brace = row.params["solution"]["transform"]
    assert saved.cluster_transforms[-1].id == original_brace["id"]
    assert saved.cluster_transforms[-1].name == original_brace["name"]
    assert changed.params["bridge_identity_seed"] == row.params["bridge_identity_seed"]
    assert changed.params["sites"] == [s.model_dump(mode="json") for s in edit.sites]
    assert changed.params["cells"] == edit.cells
    assert changed.label.endswith(f"{len(edit.cells)} sites")
    assert reply["nucleotides_compact"] == p["native_preview"]["nucleotides_compact"]
    audit(saved)
    with pytest.raises(HTTPException):
        join.edit_apply(row.id, update)
    state.undo()
    assert state.get_or_404().feature_log[idx].params == row.params
    state.load_design(saved)
    for remove in (revert_to_before_feature, delete_feature):
        remove(idx)
        restored = state.get_or_404()
        assert restored.helices == original.helices
        assert restored.strands == original.strands
        assert restored.cluster_transforms[1] == original.cluster_transforms[1]
        assert restored.cluster_transforms[0].name == (
            "Later" if remove is delete_feature else original.cluster_transforms[0].name
        )
        assert len(restored.feature_log) == idx + (remove is delete_feature)
        audit(Design.model_validate_json(restored.model_dump_json()))
        state.undo()
        assert state.get_or_404().feature_log[idx].id == row.id


@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_brace_angle_inputs_and_location_failures(session):
    from backend.api.routes_cluster_join import faces, preview

    d = source("H", lattice=session)
    r = request(d, "H")
    catalog = faces()["clusters"]
    assert [(c["brace_min_bp"], c["brace_max_bp"]) for c in catalog] == [(24, 136)] * 2
    r.sites[1].attachment_bp = 137
    for drag in (True, False):
        r.drag_preview = drag
        bad = preview(r)
        assert not bad["valid"] and bad["invalid_locations"] == [1]
    r.sites[1].attachment_bp = 80
    r.sites[0].attachment_bp = 24
    r.sites[0].angle_deg = 6
    bad = preview(r)
    assert not bad["valid"] and bad["invalid_locations"] == [0]
    r.sites[0].angle_deg = 90
    r.length_bp = 160
    r.sites[1].corner_depth = 1
    r.drag_preview = True
    p = preview(r)
    assert p["valid"], p["errors"]
    first, second = p["rotations"]
    assert [c["corner_depth"] for c in (first, second)] == [2, 1]
    assert first["stock_bp"] == second["stock_bp"] == r.length_bp
    if session == LatticeType.SQUARE:
        assert len(first["last_returns"]) == len(r.cells)
        assert (
            any(second["last_returns"])
            and first["last_returns"] != second["last_returns"]
        )
    r.sites[0].corner_depth = 40
    bad = preview(r)
    assert not bad["valid"] and bad["invalid_locations"] == []
    assert state.get_or_404() == d


@pytest.mark.parametrize(
    "session", [LatticeType.SQUARE, LatticeType.HONEYCOMB], indirect=True
)
def test_brace_offset_conflict_in_preview_and_edit(session):
    from backend.api.routes_cluster_join import (
        preview,
        apply,
        edit_context,
        edit_preview,
        faces,
    )

    d = source("A", lattice=session)
    r = request(d, "A")
    clusters = faces()["clusters"]
    bad = r.model_copy(deep=True)
    bad.sites[0].attachment_bp = clusters[0]["brace_max_bp"]
    bad.sites[1].attachment_bp = clusters[1]["brace_min_bp"]
    error = preview(bad)
    assert not error["valid"]
    assert error["invalid_locations"] == (
        [0] if session == LatticeType.HONEYCOMB else [0, 1]
    )
    p = preview(r)
    apply(r.model_copy(update=dict(preview_token=p["preview_token"])))
    row = state.get_or_404().feature_log[-1]
    ctx = edit_context(row.id)
    bad.expected_revision = ctx["revision"]
    edited = edit_preview(row.id, bad)
    assert edited["invalid_locations"] == error["invalid_locations"]
    assert not edited["valid"] and not edited.get("preview_token")


@pytest.mark.parametrize(
    "second, expected", [("Cluster 2", "Cluster 3"), ("Cluster 3", "Cluster 2")]
)
def test_brace_numbering_and_rename(session, second, expected):
    from backend.api.routes_cluster_join import preview, apply
    from backend.core.models import Design
    from scripts.agent_structure_guard import audit

    d = source("H", 2)
    a, b = d.cluster_transforms
    if a.name != "Cluster 1":
        editor.rename_cluster(a.id, "Cluster 1")
    d = editor.rename_cluster(b.id, second)
    r = request(d, "H", 2)
    token = preview(r)["preview_token"]
    apply(r.model_copy(update=dict(preview_token=token)))
    cluster = state.get_or_404().cluster_transforms[-1]
    assert cluster.name == expected
    renamed = editor.rename_cluster(cluster.id, "Tie")
    saved = Design.model_validate_json(renamed.model_dump_json())
    assert [c.name for c in saved.cluster_transforms] == ["Cluster 1", second, "Tie"]
    audit(saved)
