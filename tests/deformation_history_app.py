"""Test-only app: production routing/middleware without production job startup.

Only the dedicated S03 launcher imports this factory in a server process. Nothing
in backend/ imports it. Fixtures are bounded native recipes, never saved user models.
"""

from contextlib import asynccontextmanager, nullcontext
from hashlib import sha256
import json
import os

from fastapi import FastAPI, HTTPException

from tests.extrude_matrix_fixture import FAMILIES
from tests.routing_history_fixture import FIXTURES as ROUTING_FIXTURES
from tests import connection_history_fixture as connection_fixture

FIXTURES = {"cluster-straight", "cluster-incoming", "cluster-small", "cluster-large", "unpair", "sweep-separated", "bend-small", "twist-small", "twist-large", "repair-sweep-source", "repair-extrude-source", "history-scoped-order", "history-reorder","extrude-large", "extrude-blocked", "sweep-large", "extrude-nick-batch", "routing", "bend-large", "bend", "twist", "bend-nick", "twist-nick", "bend-chain", "bend-sweep", "twist-sweep", "sweep-extrude", "sweep-independent", "sweep-start", "sweep-detached", "sweep-nick", "sweep-nick-batch", "extrude-chain", "bend-limit", "bend-over-limit", "bend-legacy", "bend-legacy-snapshots", "bend-fixed", *FAMILIES}
TRANSFORM_FIXTURES = {"transform-single-posed", "transform-cluster-insert", "transform-organized-insert", "transform-posed-large", "transform-posed-insert", "transform-failure", "transform-owner", "transform-joint", "transform-linked", "transform-small", "transform-large"}
CORE_REPAIR_FIXTURES = {'repair-core-bend', 'repair-core-twist', 'repair-core-cluster_create',
                       'repair-core-cluster_op', 'repair-core-nucleotide-transform', 'repair-core-routing',
                       'repair-core-cascade'}
FIXTURES.update(CORE_REPAIR_FIXTURES)
FIXTURES.add('sweep-end-window')
FIXTURES.update({'polymer-circle-honeycomb', 'polymer-circle-square'})
FIXTURES.update({"connection-np-small", "connection-np-large"})
FIXTURES.update({'asset-fit', 'asset-empty', 'asset-generated', 'asset-fit-navigation'})


FIXTURES.add('linear-period')


def fixture(kind):
    if kind == 'linear-period':
        from tests.test_linear_pattern_selections import native_period_source
        return native_period_source()
    if kind in {'polymer-circle-honeycomb', 'polymer-circle-square'}:
        from backend.api import headless_build as build, state
        from backend.api.routes_scaffold_routing import route_for_polymerization_endpoint
        from backend.core.models import LatticeType
        square = kind.endswith('square')
        lattice = LatticeType.SQUARE if square else LatticeType.HONEYCOMB
        cells = ([[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]] if square
                 else [[1, 1], [1, 2], [1, 3], [0, 3], [0, 2], [0, 1]])
        with build.scratch_session(lattice):
            build.create_bundle(cells, 1194, lattice=lattice, name='__e2e__polymer-circle')
            build.auto_scaffold()
            build.full_autostaple()
            route_for_polymerization_endpoint()
            return state.get_or_404().model_copy(deep=True)
    if kind == 'asset-fit-navigation':
        from tests.test_part_numerical_navigation import fitted
        return fitted.__wrapped__()
    if kind == 'sweep-end-window':
        from backend.api import headless_build as build
        from tests.test_scaffold_continuation_fallback import author_sweep, ORIGINAL_END

        with build.scratch_session():
            author_sweep(ORIGINAL_END)
            return build.auto_scaffold()
    if kind == 'asset-generated':
        from tests.test_generated_asset_recipe import native_source
        return native_source('__e2e__generated-assets')
    if kind in {'asset-fit', 'asset-empty'}:
        from backend.core.part_history_contract import create_empty_part
        from tests.test_part_pending_np_connections import native_prefix, append
        if kind == 'asset-empty':
            return create_empty_part('__e2e__assets', 'HONEYCOMB')
        return append(native_prefix.__wrapped__(), 'assign-scaffold-sequence',
            {'_proof_version': 1, 'scaffold_name': 'M13mp18'}, 'scaffold-sequence')
    if kind in {"connection-np-small", "connection-np-large"}:
        from scripts.benchmark_np_application_route import fixture as np_fixture
        from backend.api.part_recipe_edit import regenerate
        source = np_fixture(6, 2, 0) if kind.endswith("small") else np_fixture(16, 16, 16)
        # Ordinary UI starts before the first candidate; all owners and topology
        # still come from the same authentic native recipe as HTTP qualification.
        if kind.endswith("small"):
            source = regenerate(source, source.feature_log[:5], lambda: None)
        return source.copy_with(name="__e2e__" + kind)
    if kind in CORE_REPAIR_FIXTURES:
        from tests.test_part_core_repair import core_fixture, changed
        if kind == 'repair-core-cascade':
            from tests.test_part_transform_preview import snapshot
            from uuid import uuid4
            source = fixture('bend-sweep')
            source = snapshot(source, 'nick', {'helix_id': source.helices[0].id,
                'bp_index': 7, 'direction': 'FORWARD'}, 'later-routing')
            return snapshot(source, 'extrude-segment', {'cells': [[8, 8]], 'length_bp': 3,
                'plane': 'XY', 'history_seed': str(uuid4())}, 'independent-extrusion')
        if kind != 'repair-core-routing':
            source = core_fixture(kind.removeprefix('repair-core-'))[1]
            if kind in {'repair-core-bend', 'repair-core-twist', 'repair-core-cluster_create'}:
                from tests.test_part_transform_preview import snapshot
                source = snapshot(source, 'nick', {'helix_id': source.helices[0].id,
                    'bp_index': 7, 'direction': 'FORWARD'}, 'later-routing')
            return source.copy_with(name='__e2e__' + kind)
        from tests.test_part_routing_edit_native_matrix import prepared_case, parent, with_suffix
        prefix, params, _ = prepared_case('nick', False)
        source = with_suffix(parent(prefix, [('nick', params, 'repair-child')]))
        source.feature_log[-3].children[0].params = changed(params, ['helix_id'], 'missing-core-target')
        return source.copy_with(name='__e2e__' + kind)
    if kind in connection_fixture.FIXTURES:
        return connection_fixture.fixture(kind)
    from uuid import uuid4

    from backend.api.crud import BundleRequest
    from backend.core.models import DeformationLogEntry, DeformationOp, MinorMutationLogEntry, RoutingClusterLogEntry, SnapshotLogEntry
    from backend.core.part_history_contract import create_empty_part
    from tests.test_part_deformation_preview import _append

    if kind == "cluster-straight":
        from backend.api.state import encode_design_snapshot
        source = fixture("unpair")
        pre, pre_size = encode_design_snapshot(create_empty_part("__e2e__unpair", "HONEYCOMB"))
        post, post_size = encode_design_snapshot(source)
        return source.copy_with(feature_log=[source.feature_log[0].model_copy(update={
            "evicted": False, "design_snapshot_gz_b64": pre, "snapshot_size_bytes": pre_size,
            "post_state_gz_b64": post, "post_state_size_bytes": post_size})])

    if kind in {"cluster-small", "cluster-large"}:
        return fixture(kind.replace("cluster-", "transform-"))
    if kind == "cluster-incoming":
        from tests.test_group_dissolve_command import source, _incoming
        design = source()
        for family in ("frame", "child", "joint", "deformation-id"):
            design, _ = _incoming(design, family)
        return design

    if kind in ROUTING_FIXTURES:
        from tests.routing_history_fixture import fixture as routing_fixture
        return routing_fixture(kind)
    if kind == "routing-refusal":
        from tests.test_part_routing_owned_edit import recipe
        return recipe()[0]

    if kind == "unpair":
        from tests.test_part_transform_preview import snapshot
        return snapshot(create_empty_part("__e2e__unpair", "HONEYCOMB"), "bundle-create",
                        BundleRequest(cells=[[0, 0], [0, 1]], length_bp=8,
                                      ligate_adjacent=False, history_seed=uuid4()).model_dump(mode="json"),
                        "bundle")

    if kind == 'sweep-separated':
        from tests.test_sweep_separated_strands import separated_source
        return separated_source()
    if kind in {"transform-organized-insert", "transform-cluster-insert"}:
        from tests.test_compound_member_chronology import recipe
        from tests.test_part_transform_preview import snapshot
        source, _ = recipe()
        # Keep unrelated animation-default authoring out of movement acceptance.
        from backend.core.models import DesignAnimation
        source = source.copy_with(animations=[DesignAnimation(name="animation 1")])
        if kind == "transform-cluster-insert":
            return source
        return snapshot(source, "group-organize", {"expected_placement_ids": [
            owner.id for owner in source.cluster_transforms]}, "organize")
    if kind == "transform-posed-insert":
        from tests.test_compound_member_history import history_recipe
        return history_recipe().copy_with(name="__e2e__transform-posed-insert")
    if kind == "transform-failure":
        from tests.test_part_transform_downstream_failure import causal_transform_recipe
        return causal_transform_recipe("__e2e__transform-failure")
    if kind in {"transform-joint", "transform-linked"}:
        from tests.test_part_transform_constraint_history import constraint_recipe
        return constraint_recipe("joint" if kind == "transform-joint" else "duplex", name=f"__e2e__{kind}")[0]
    if kind == "transform-single-posed":
        from tests.test_part_transform_preview import source_recipe
        return source_recipe("nucleotide-transform", suffix=False)
    if kind == "transform-owner":
        from tests.test_part_transform_preview import source_recipe
        return source_recipe(name="__e2e__transform-owner")
    if kind not in FIXTURES | TRANSFORM_FIXTURES | {"routing-large", "routing-visual"}:
        raise ValueError("Unknown fixture")
    if kind in {'repair-sweep-source', 'repair-extrude-source'}:
        from tests.test_part_geometry_reference_repair import fixture as repair_fixture
        family, field = ('sweep', 'source_helix_id') if kind == 'repair-sweep-source' else ('extrude-continuation', 'source_frame_id')
        return repair_fixture(family, field)[1]
    if kind == "history-scoped-order":
        from tests.test_part_history_reorder import scoped_sweep_source
        return scoped_sweep_source()
    if kind == "history-reorder":
        from backend.api.crud import _build_bundle
        from backend.api.part_proof_commands import execute
        from backend.core.models import ClusterRigidTransform
        from backend.core.part_history_proof import import_root
        source = _build_bundle([(0, 0)], BundleRequest(cells=[[0, 0]], length_bp=21, name="__e2e__history-reorder"))
        source.cluster_transforms.extend(ClusterRigidTransform(id=i) for i in ["a", "b", "c"])
        source.recipe_root = import_root(source)
        log = []
        for identity in ["a", "b", "c"]:
            params = {"joint_id": identity, "cluster_id": identity, "local_axis_origin": [0, 0, 0],
                      "local_axis_direction": [0, 0, 1], "_proof_version": 1}
            source = execute("joint-place", source, params)
            log.append(RoutingClusterLogEntry(id=identity, children=[MinorMutationLogEntry(
                id=identity + "-child", op_subtype="joint-place", label=identity, params=params)]))
        return source.copy_with(feature_log=log)
    if kind == "sweep-large":
        from backend.core.sweep import SweepRequest
        from tests.test_part_sweep_preview import snapshot
        from tests.test_group_lineage_resize_pipeline import minor
        source = create_empty_part("__e2e__history-sweep-large", "HONEYCOMB")
        source = snapshot(source, "sweep", SweepRequest(
            sweep_id=str(uuid4()), cells=[[r, c] for r in range(6) for c in range(3)],
            points_nm=[[0, 0, 0], [0, 0, 171.36]], ligate_adjacent=False,
        ).model_dump(mode="json"), "selected-sweep")
        return minor(source, "nick-batch", {"nicks": [
            {"helix_id": source.helices[0].id, "bp_index": 200, "direction": "FORWARD"}]})
    if kind in {"extrude-nick-batch", "extrude-blocked", "extrude-large"}:
        from tests.test_part_extrusion_edit_routes import append
        from tests.test_group_lineage_resize_pipeline import minor
        source = create_empty_part("__e2e__history-extrude", "HONEYCOMB")
        source = append(source, "extrude-frame", {
            "history_seed": str(uuid4()),
            "cells": [[r, c] for r in range(6) for c in range(3)] if kind == "extrude-large" else [[0, 0]],
            "length_bp": 504 if kind == "extrude-large" else 14,
            "plane": "XY", "translation_nm": [4, 0, 0],
            "expected_design_id": source.id, "expected_revision": 0,
        }, "selected-extrude")
        source = minor(source, "nick-batch", {"nicks": [
            {"helix_id": source.helices[0].id, "bp_index": bp, "direction": "FORWARD"}
            for bp in (1, 10)]})
        source.feature_log[-1].children[0].label = "Output nick pair"
        if kind == "extrude-blocked":
            source = minor(source, "nick-batch", {"nicks": [
                {"helix_id": source.helices[0].id, "bp_index": 3, "direction": "FORWARD"}]})
            source.feature_log[-1].children[-1].label = "Later nick"
        return source
    if kind in {"sweep-nick", "sweep-nick-batch"}:
        from tests.test_part_sweep_preview_sessions import recipe
        return recipe(downstream="batch" if kind.endswith("-batch") else True, name="__e2e__history-sweep")
    if kind in FAMILIES:
        from tests.extrude_matrix_fixture import fixture as matrix_fixture
        return matrix_fixture(kind)
    if kind in {"bend-small", "twist-small", "bend-large", "twist-large", "transform-small", "transform-large", "transform-posed-large"}:
        # C8 native recipes: 6 x 84 and 18 x 504 bp honeycomb, scaffolded
        # and autostapled. The large Bend recipe is unchanged from S61.
        from backend.api import headless_build as hb, state as design_state
        from backend.core.models import LatticeType

        with hb.scratch_session():
            design_state.load_design(create_empty_part("__e2e__history-bend", "HONEYCOMB"))
            large = kind.endswith("-large")
            cells = [(r, c) for r in range(6 if large else 3) for c in range(3 if large else 2)]
            hb.create_bundle(cells, 504 if large else 84, lattice=LatticeType.HONEYCOMB)
            hb.auto_scaffold(seamless=True)
            hb.full_autostaple()
            planes = (100, 200) if large else (20, 60)
            helices = [h.id for h in design_state.get_or_404().helices]
            if kind.startswith("bend"):
                hb.add_bend(*planes, curvature_deg_per_bp=0.3, affected_helix_ids=helices)
            elif kind.startswith("twist"):
                hb.add_twist(*planes, total_degrees=30, affected_helix_ids=helices)
            else:
                from backend.core.models import ClusterOpLogEntry
                source = design_state.get_or_404()
                if kind == "transform-posed-large":
                    from tests.test_part_transform_preview import snapshot
                    from tests.test_part_transform_inputs import pose
                    source = snapshot(source, "nucleotide-transform-batch", {
                        "history_seed": str(uuid4()), "transforms": [
                            pose(helix_id=helix.id, bp_index=4, translation=[0.2, 0.1, 0])
                            for helix in source.helices]}, "prior-residue-poses")
                return _append(source, ClusterOpLogEntry(id="selected-transform",
                    cluster_id=source.cluster_transforms[0].id, translation=[1, 2, 3],
                    rotation=[0, 0, 0, 1], pivot=[0, 0, 0], proof_version=1, source="manual-test"))
            return design_state.get_or_404()
    if kind in {"routing", "routing-large", "routing-visual"}:
        # Autostapled 6HB with one positional (v2) staple-end resize: routing step
        # editor and region autostaple browser checks.
        from backend.api import headless_build as hb, state as design_state
        from backend.core.models import LatticeType

        with hb.scratch_session():
            design_state.load_design(create_empty_part("__e2e__history-bend", "HONEYCOMB"))
            large = kind != "routing"
            cells = [(r, c) for r in range(6 if large else 3) for c in range(3 if large else 2)]
            hb.create_bundle(cells, 504 if kind == "routing-large" else 84, lattice=LatticeType.HONEYCOMB)
            hb.auto_scaffold(seamless=True)
            hb.full_autostaple()
            design = design_state.get_or_404()
            staple = min((s for s in design.strands if s.strand_type.value == "staple" and len(s.domains) >= 2),
                         key=lambda s: max(max(d.start_bp, d.end_bp) for d in s.domains))
            hb.resize_strand_end(staple.id, staple.domains[0].helix_id, "5p", -1)
            return design_state.get_or_404()
    if kind == "extrude-chain":
        source = fixture("bend-sweep")
        row = source.feature_log[0]
        row.evicted = True
        row.design_snapshot_gz_b64 = "poisoned-before"
        row.post_state_gz_b64 = "poisoned-after"
        return source
    if kind == "bend-legacy":
        # Same native rows without an explicit recipe root, like pre-overhaul saved
        # files: the isolated editor refuses it and the legacy editor takes over.
        return fixture("bend").copy_with(recipe_root=None)
    if kind == "bend-legacy-snapshots":
        # Pre-overhaul shape with recovery snapshots: unseeded bundle row, bend
        # without a proof version, no recipe root. Convertible (bend stays editable).
        from backend.api.state import encode_design_snapshot
        from backend.core.part_history_proof import root_design
        native = fixture("bend")
        bundle_row, bend_row = native.feature_log
        empty = root_design(native.recipe_root)
        after_bundle = part_proof_commands_execute(bundle_row, empty)
        pre, _ = encode_design_snapshot(empty)
        post, _ = encode_design_snapshot(after_bundle)
        legacy_bundle = bundle_row.model_copy(update={
            "params": {k: v for k, v in bundle_row.params.items() if k not in {"_proof_version", "history_seed"}},
            "design_snapshot_gz_b64": pre, "post_state_gz_b64": post, "evicted": False})
        return native.copy_with(recipe_root=None, feature_log=[legacy_bundle, bend_row.model_copy(update={"proof_version": None})])
    if kind == "bend-fixed":
        # A downstream fixed-endpoint bend overlapping the edited bend: changing
        # the upstream curvature makes it unregenerable (contract C4).
        from backend.core import deformation
        source = fixture("bend")
        helices = [deformation.effective_helix_for_geometry(h, source) for h in source.helices]
        start = min(h.bp_start for h in helices)
        ends = [tuple(float(x) for x in deformation._frame_at_bp(source, bp - start, helices)[0]) for bp in (10, 20)]
        fixed = DeformationOp(id="fixed-bend", type="bend", plane_a_bp=10, plane_b_bp=20,
                              affected_helix_ids=[h.id for h in source.helices], cluster_ids=[],
                              params={"kind": "bend", "curvature_deg_per_bp": .25, "direction_deg": 0, "endpoints": ends})
        later = DeformationLogEntry(id="fixed-feature", deformation_id=fixed.id, op_snapshot=fixed, proof_version=1)
        source = _append(source, later)
        source.feature_log[-1] = later.model_copy(update={"op_snapshot": source.deformations[-1]})
        return source
    if kind in {"sweep-extrude", "sweep-independent", "sweep-start", "sweep-detached"}:
        from tests.sweep_history_fixture import fixture as sweep_fixture
        return sweep_fixture("end" if kind == "sweep-extrude" else kind.removeprefix("sweep-"))
    variant = kind
    kind = "twist" if kind in {"twist", "twist-sweep", "twist-nick"} else "bend"
    name = f"__e2e__history-{kind}"
    source = create_empty_part(name, "HONEYCOMB")
    count = {"bend-chain": 4, "bend-limit": 16, "bend-over-limit": 17}.get(variant, 1)
    length = 32 if count >= 16 else 42
    params = BundleRequest(cells=[[0, col] for col in range(count)], length_bp=length, name=name,
                           history_seed=uuid4()).model_dump(mode="json")
    source = _append(source, SnapshotLogEntry(
        op_kind="bundle-create", label="Native bounded bundle",
        params={**params, "_proof_version": 1},
    ))
    op = DeformationOp(
        id="preview-operation", type=kind, plane_a_bp=4, plane_b_bp=min(32, length - 4),
        affected_helix_ids=[helix.id for helix in source.helices],
        params={"kind": kind, **({"curvature_deg_per_bp": .25, "direction_deg": 0}
                               if kind == "bend" else {"total_degrees": 8})},
    )
    entry = DeformationLogEntry(id="edited-feature", deformation_id=op.id,
                                op_snapshot=op, proof_version=1)
    source = _append(source, entry)
    source.feature_log[-1] = entry.model_copy(update={"op_snapshot": source.deformations[-1]})
    if variant == "bend-chain":
        later = DeformationOp(id="later-twist", type="twist", plane_a_bp=6, plane_b_bp=28,
                              affected_helix_ids=[helix.id for helix in source.helices],
                              params={"kind": "twist", "total_degrees": 8})
        suffix = DeformationLogEntry(id="later-feature", deformation_id=later.id,
                                    op_snapshot=later, proof_version=1)
        source = _append(source, suffix)
        source.feature_log[-1] = suffix.model_copy(update={"op_snapshot": source.deformations[-1]})
    if variant in {"bend-sweep", "twist-sweep"}:
        from tests.test_bend_sweep_history import append_attached_sweep
        source = append_attached_sweep(source)
    if variant in {"bend-nick", "twist-nick"}:
        # Reuse the existing native nick convention and identity rules.
        child = MinorMutationLogEntry(
            id="nick-child", op_subtype="nick", label="Downstream native nick",
            params={"_proof_version": 1, "helix_id": source.helices[0].id,
                    "bp_index": 7, "direction": "FORWARD"},
        )
        row = RoutingClusterLogEntry(id="downstream-nick", children=[child], evicted=True,
            pre_state_gz_b64="poisoned-routing-before", post_state_gz_b64="poisoned-routing-after")
        updated = _append(source, child)
        source = updated.copy_with(feature_log=[*source.feature_log, row])
        source.feature_log[0].evicted = True
        source.feature_log[0].design_snapshot_gz_b64 = "poisoned-before"
        source.feature_log[0].post_state_gz_b64 = "poisoned-after"
    return source


def part_proof_commands_execute(entry, design):
    from backend.api.part_proof_commands import execute
    from backend.core.part_overlay_commands import command_input
    kind, params = command_input(entry)
    return execute(kind, design, params)


def cold_replay(source):
    """Test oracle: execute only explicit root and authored command inputs."""
    from backend.core.part_history_proof import root_design, command_rows
    from backend.api.part_proof_commands import execute

    expected = root_design(source.recipe_root, input_sources=source.input_sources)
    for _, kind, params in command_rows(source, 100):
        expected = execute(kind, expected, params)
    return expected


def create_app():
    if os.environ.get("NADOC_ATTACHMENT_VARIANT"):
        from tests.attachment_latency_experiments import install
        install()
    if os.environ.get("NADOC_ATTACHMENT_PROFILE") == "1":
        from tests.attachment_latency_profile import install
        install()
    if os.environ.get("NADOC_CONTEXT_PROFILE") == "1":
        from tests.context_benchmark_profile import install
        install()
    sealed = os.environ.get("NADOC_HISTORY_E2E_SEALED") == "1"
    transforms = os.environ.get("NADOC_HISTORY_E2E_TRANSFORMS") == "1"
    connections = os.environ.get("NADOC_HISTORY_E2E_CONNECTIONS") == "1"
    from tests import sealed_history_fixture as sealed_fixture

    from backend.api import assembly, doc_context, main, state
    from backend.api import part_deformation_preview_sessions as host
    from backend.api import routes_part_deformation_preview as routes
    from backend.api import routes_part_sweep_preview as sweep_routes
    from backend.api import routes_part_transform_preview as transform_routes
    from backend.api import part_group_organization_gate as group_gate

    @asynccontextmanager
    async def lifespan(_app):
        from backend.api import part_evaluation_capture as asset_policy
        if os.environ.get('NADOC_HISTORY_E2E_ASSETS') == '1':
            assert asset_policy.NP_FITTING_APPEND_ENABLED and asset_policy.BIOTIN_APPEND_ENABLED
            assert asset_policy.GENERATED_ASSETS_ENABLED, 'Asset checks must use production gates'
        from backend.api import part_evaluation_comparison as comparison
        if os.environ.get('NADOC_HISTORY_E2E_REPAIR') == '1':
            assert comparison.DNA_COMPARISON_ENABLED, 'DNA comparison must use the production gate'
        assert sweep_routes.SWEEP_PREVIEW_ENABLED, "Sweep production preview must be enabled"
        previous = routes.DEFORMATION_PREVIEW_ENABLED
        assert transform_routes.TRANSFORM_PREVIEW_ENABLED, "Transform production preview must be enabled"
        previous_group = group_gate.GROUP_ORGANIZATION_ENABLED
        routes.DEFORMATION_PREVIEW_ENABLED = True
        if transforms:
            group_gate.GROUP_ORGANIZATION_ENABLED = True
        from unittest.mock import patch
        from backend.api.nanoparticle_search_workers import SearchWorkers
        serial_attachment = (patch('backend.api.nanoparticle_search_workers.SearchWorkers',
                                   lambda: SearchWorkers(count=0))
                             if os.environ.get('NADOC_NP_SERIAL_SEARCH') == '1' else nullcontext())
        try:
            with (sealed_fixture.enabled() if sealed else nullcontext()), serial_attachment:
                # Mirror production's source-free interpreter startup. No
                # fixture design, target or candidate is prepared here.
                from backend.api.nanoparticle_attachment_warmup import prime
                prime()
                yield
        finally:
            from backend.api.nanoparticle_attachment_warmup import shutdown as shutdown_attachment_warmup
            shutdown_attachment_warmup()
            from backend.api.corner_background import shutdown
            shutdown()
            host.clear_for_testing()
            for identity in tuple(state._sessions):
                if identity.startswith("__e2e__history-"):
                    state.drop_doc(identity)
            routes.DEFORMATION_PREVIEW_ENABLED = previous
            group_gate.GROUP_ORGANIZATION_ENABLED = previous_group

    # Copy route list; never add fixture routes to main.app or replace its lifespan.
    from starlette.middleware import Middleware
    middleware = [Middleware(sealed_fixture.FixtureDispatch, *item.args, **item.kwargs)
                  if sealed and item.cls is sealed_fixture.StrictPartDispatch else item
                  for item in main.app.user_middleware]
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None,
                  middleware=middleware,
                  exception_handlers=dict(main.app.exception_handlers), lifespan=lifespan)

    def require_doc():
        admitted = {"__e2e__history-bend", "__e2e__history-twist"}
        if transforms:
            admitted.add("__e2e__history-transform")
        if doc_context.get_current_doc() not in admitted:
            raise HTTPException(403, "Only explicitly enabled isolated history fixtures are admitted")

    @app.post("/api/__e2e__/history/seed/{kind}")
    def seed(kind: str):
        require_doc()
        if kind not in FIXTURES | ROUTING_FIXTURES | {"routing-refusal", "routing-large", "routing-visual"} and not (transforms and kind in TRANSFORM_FIXTURES) and not (connections and kind in connection_fixture.FIXTURES):
            raise HTTPException(422, "Unknown fixture")
        if sealed:
            if kind not in {"bend", "twist"}:
                raise HTTPException(422, "Sealed desktop fixtures are Bend/Twist only")
            sealed_fixture.seed(fixture(kind))
            return {"ok": True, "sealed": True}
        state.load_design(fixture(kind))
        # Nonempty redo is essential: Cancel must preserve it, Apply must clear it.
        current = state.get_or_404()
        if current.group_organization is not None:
            from backend.api.part_group_organization_recording import apply
            visibility = current.visibility_state.model_dump(mode="json")
            visibility["hidden_part_group_ids"] = [current.group_organization.groups[0].id]
            apply("visibility-update", {"visibility_state": visibility}, expected_revision=state._session().revision)
        else:
            state.set_design(current.copy_with())
        state.undo()
        return {"ok": True}

    @app.get("/api/__e2e__/history/checkpoint")
    def checkpoint():
        require_doc()
        def digest(value):
            return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

        if sealed:
            result = sealed_fixture.checkpoint()
        else:
            with state._lock:
                session = state._session()
                result = {"design": session.design.model_dump(mode="json"),
                          "revision": session.revision,
                          "history": [digest(d.model_dump(mode="json")) for d in session.history],
                          "redo": [digest(d.model_dump(mode="json")) for d in session.redo]}
        workspace = assembly._WORKSPACE_DIR
        result["files"] = {str(p.relative_to(workspace)): sha256(p.read_bytes()).hexdigest()
                           for p in workspace.rglob("*") if p.is_file()}
        return result

    @app.get("/api/__e2e__/history/proof")
    def proof(numerical: bool = False):
        require_doc()
        from backend.api.part_proof_commands import dependencies, execute
        from backend.core.part_history_contract import assess_part_history

        if sealed:
            source = sealed_fixture.source()
        else:
            with state._lock:
                source = state._session().design.model_copy(deep=True)
        if numerical:
            from backend.api.part_proof_commands import execute_long
            from backend.api.part_evaluation_worker import native_thread_limit
            with native_thread_limit():
                result = assess_part_history(source, execute=execute_long, dependencies=dependencies)
        else:
            result = assess_part_history(source, execute=execute, dependencies=dependencies)
        if (source.feature_log[-1].id == "downstream-nick" or source.feature_log[0].id == "selected-sweep"
                or any(row.id in {"selected-parent", "routing"} for row in source.feature_log)):
            from backend.core.design_geometry import _geometry_for_design
            from tests.test_part_deformation_preview import authoring
            expected = cold_replay(source)
            result["cold_replay"] = {
                "authoring": authoring(expected), "geometry": _geometry_for_design(expected),
                "authoring_equal": authoring(source) == authoring(expected),
                "geometry_equal": _geometry_for_design(source) == _geometry_for_design(expected),
            }
        return result

    @app.get("/api/__e2e__/history/resources")
    def resources():
        require_doc()
        import psutil

        with host._lock:
            retained = {"sessions": len(host._entries), "tombstones": len(host._tombstones),
                        "document_sessions": int(doc_context.get_current_doc() in host._entries)}
        return {**retained, "rss_bytes": psutil.Process().memory_info().rss}

    @app.delete("/api/__e2e__/history/close")
    def close():
        require_doc()
        state.drop_doc(doc_context.get_current_doc())
        return {"ok": True}

    # Production has a final static mount: fixture routes must precede it.
    app.router.routes.extend(main.app.routes)
    if os.environ.get("NADOC_ATTACHMENT_VARIANT"):
        from tests.attachment_latency_experiments import install_routes
        install_routes(app)
    return app
