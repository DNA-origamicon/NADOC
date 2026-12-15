"""A local Bend/Twist must leave the rest of a solved corner fixed."""

from uuid import uuid4

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import headless_build as editor, state
from backend.api import part_deformation_preview_sessions as sessions
from backend.api.part_proof_commands import dependencies, execute
from backend.api.routes_clusters import AddClusterBody, add_cluster
from backend.api.routes_corner import CreateCornerRequest, create_corner
from backend.api.routes_deformation import AddDeformationBody, add_deformation
from backend.core.corner_deformation_scope import corner_spans
from backend.core.design_geometry import _geometry_for_design
from backend.core.models import Design, Direction, LatticeType
from backend.core.part_dna_comparison_codec import unpack_records
from backend.core.part_history_contract import assess_part_history
from tests.test_part_deformation_preview_sessions import update
from tests.test_phase_miter_transport import beam, cut


@pytest.fixture(autouse=True)
def close_previews():
    try:
        yield
    finally:
        sessions.clear_for_testing()


def selection(ids, lo, hi):
    return AddClusterBody(
        name="Cluster 3",
        helix_ids=ids,
        base_ids=[
            dict(helix_id=hid, bp_index=bp, direction=direction)
            for hid in ids
            for bp in range(lo, hi + 1)
            for direction in Direction
        ],
    )


def opening(d, cluster, kind):
    return dict(
        mode="create",
        preview_id=str(uuid4()),
        feature_id=str(uuid4()),
        expected_design_id=d.id,
        expected_revision=state.revision(),
        type=kind,
        targets=[dict(kind="cluster", id=cluster.id)],
        cluster_ids=[cluster.id],
    )


def positions(records):
    return {
        (r["helix_id"], r["bp_index"], r["direction"]): np.asarray(
            r["backbone_position"]
        )
        for r in records
    }


@pytest.mark.parametrize(
    "mode,lattice,kind",
    [
        ("moving", LatticeType.HONEYCOMB, "bend"),
        ("fixed", LatticeType.SQUARE, "twist"),
        ("independent", LatticeType.SQUARE, "bend"),
        ("routed", LatticeType.SQUARE, "twist"),
        ("routed-after-twist", LatticeType.SQUARE, "bend"),
    ],
)
def test_new_cluster_preview_apply_and_replay(mode, lattice, kind):
    with editor.scratch_session(lattice):
        d = beam(lattice)
        if mode == "routed-after-twist":
            d = editor.add_twist(10, 145, total_degrees=15)
        if mode.startswith("routed"):
            create_corner(
                CreateCornerRequest(
                    expected_design_id=d.id,
                    expected_revision=state.revision(),
                    cluster_id=d.cluster_transforms[0].id,
                    position_bp=80,
                    angle_deg=90,
                    direction_deg=0,
                )
            )
            d = state.get_or_404()
        else:
            if mode == "moving":
                editor.add_twist(5, 150, total_degrees=20)
            d, _ = cut()
        lo, hi = (110, 160) if mode == "moving" else (0, 50)
        if mode == "independent":
            editor.extrude_segment([[10, 10], [10, 11]], 80, 0, ligate_adjacent=False)
        else:
            ids = (
                [h.id for h in d.helices if ":incoming-frame:" in h.lattice_frame_id]
                if mode.startswith("routed")
                else d.cluster_transforms[int(mode == "moving")].helix_ids
            )
            created = add_cluster(selection(ids, lo, hi))
            assert created["design"]["corner_spans_bp"] == corner_spans(d)
        d = state.get_or_404()
        cluster = d.cluster_transforms[-1]
        before = _geometry_for_design(d)
        original = positions(before)
        request = opening(d, cluster, kind)
        if mode == "fixed":
            request["targets"] = (
                None  # Same exact selection through placement-only input.
            )
        opened = sessions.prepare_create(request)
        if mode != "independent":
            ranges = opened["selected_scope"]["target_ranges"]
            assert all(lo <= r["start_bp"] <= r["end_bp"] <= hi for r in ranges)
        params = (
            dict(kind=kind, total_degrees=15)
            if kind == "twist"
            else dict(kind=kind, curvature_deg_per_bp=0.3)
        )
        draft = dict(plane_a_bp=lo, plane_b_bp=hi, params=params)
        preview = sessions.evaluate(update(opened, params=draft))
        assert state.get_or_404() == d
        block = dict(preview["candidate"]["nucleotides"])
        if block.pop("rows_ref", None):
            block["rows"] = opened["before"]["nucleotides"]["rows"]
        decoded = unpack_records(block)
        sessions.apply(update(opened, sequence=2, params=draft))
        saved = Design.model_validate_json(state.get_or_404().model_dump_json())
        applied = _geometry_for_design(saved)
        assert decoded == applied
        if mode != "independent":
            assert "selection boundary" in preview["feasibility"]["message"]
        if mode.startswith("routed"):
            inserts = [r["corner_inserts"] for r in before if "corner_inserts" in r]
            assert inserts and inserts == [
                r["corner_inserts"] for r in applied if "corner_inserts" in r
            ]
        current = positions(applied)
        assert current.keys() == original.keys()
        moved = {
            key
            for key, point in current.items()
            if not np.allclose(point, original[key], atol=1e-8, rtol=0)
        }
        assert moved
        assert all(
            hid in cluster.helix_ids and (mode == "independent" or lo <= bp <= hi)
            for hid, bp, _ in moved
        )
        assert all(
            not (a <= bp <= b)
            for hid, (a, b) in corner_spans(d).items()
            for h, bp, _ in moved
            if h == hid
        )
        proof = assess_part_history(saved, execute=execute, dependencies=dependencies)
        assert proof["status"] == "verified", proof


def test_one_corner_anchor_in_a_new_cluster_blocks_both_entry_points():
    with editor.scratch_session(LatticeType.SQUARE):
        beam(LatticeType.SQUARE)
        d, _ = cut()
        hid = d.helices[0].id
        anchor = corner_spans(d)[hid][0]
        add_cluster(selection([hid], 0, anchor))
        d = state.get_or_404()
        request = opening(d, d.cluster_transforms[-1], "bend")
        revision = state.revision()
        with pytest.raises(HTTPException, match="Separate the cluster"):
            sessions.prepare_create(request)
        # Planes alone cannot exclude the selected anchor.
        with pytest.raises(HTTPException, match="Separate the cluster"):
            add_deformation(
                AddDeformationBody(
                    type="bend",
                    targets=request["targets"],
                    plane_a_bp=10,
                    plane_b_bp=20,
                    params=dict(kind="bend", curvature_deg_per_bp=0.5),
                )
            )
        assert state.revision() == revision


def test_direct_cluster_id_preserves_exact_membership():
    with editor.scratch_session(LatticeType.SQUARE):
        beam(LatticeType.SQUARE)
        d, _ = cut()
        add_cluster(selection(d.cluster_transforms[1].helix_ids, 115, 160))
        cluster = state.get_or_404().cluster_transforms[-1]
        result = editor.add_twist(120, 150, total_degrees=12, cluster_ids=[cluster.id])
        op = result.deformations[-1]
        assert len(op.target_ranges) == len(cluster.base_ids)
        assert all(115 <= r.start_bp <= r.end_bp <= 160 for r in op.target_ranges)
        assert (
            assess_part_history(result, execute=execute, dependencies=dependencies)[
                "status"
            ]
            == "verified"
        )
