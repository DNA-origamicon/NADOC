"""Continuous backbone paths must survive the generic connection graph."""
import pytest

from backend.api import headless_build as hb, state
from backend.api.crud import create_design, CreateDesignRequest
from backend.api.doc_context import _skip_geometry
from backend.api.routes_corner import create_corner, CreateCornerRequest
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import assess_part_history
from backend.core.scaffold_connections import scaffold_connections, connection_routing_version
from backend.core.scaffold_safety import _has_backbone_edge
from backend.core.topology_integrity import slot, junction_errors


def _native_connected_source(corner):
    create_design(CreateDesignRequest(name='Connected tracks', lattice_type=LatticeType.SQUARE))
    cells = [(r, c) for r in range(2) for c in range(4)]
    hb.extrude_segment(cells, 139, 0, ligate_adjacent=False)
    d = state.get_or_404()
    source = d.helices[0].id
    if corner:
        from backend.core.corner_topology import corner_output_id
        create_corner(CreateCornerRequest(cluster_id=d.cluster_transforms[0].id,
            position_bp=102, angle_deg=90, direction_deg=0,
            expected_design_id=d.id, expected_revision=state.revision()))
        op = state.get_or_404().feature_log[-1].params['operation_id']
        source = corner_output_id(op, 'outgoing-helix', source)
    hb.sweep(cells, [[0, 0, 0], [0, 0, 34]], source_helix_id=source,
             source_end='end', ligate_adjacent=False)
    return state.get_or_404()


def _occupied(d):
    return {slot(dm.helix_id, bp, dm.direction)
            for s in d.scaffolds() for dm in s.domains
            for bp in range(min(dm.start_bp, dm.end_bp), max(dm.start_bp, dm.end_bp) + 1)}


@pytest.mark.parametrize('corner', [False, True])
@pytest.mark.parametrize('seamless', [False, True])
def test_native_connections_route_cover_and_independently_replay(corner, seamless):
    from backend.api.part_proof_commands import dependencies, execute
    with hb.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            before = _native_connected_source(corner)
            bonds = scaffold_connections(before)
            assert len(bonds) == (16 if corner else 8)
            after = hb.auto_scaffold(seamless=seamless)
            assert len(after.scaffolds()) == 1
            assert _occupied(before) <= _occupied(after)
            assert after.forced_ligations == before.forced_ligations
            assert after.cluster_transforms == before.cluster_transforms
            assert [s for s in after.strands if not s.is_scaffold] == [s for s in before.strands if not s.is_scaffold]
            assert all(_has_backbone_edge(after, edge) for edge in bonds)
            assert junction_errors(after) == []
            assert after.feature_log[-1].params['connection_routing'] == (2 if corner else 1)
            reopened = Design.model_validate_json(after.model_dump_json())
            proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified', proof
        finally:
            _skip_geometry.reset(token)


def test_legacy_mixed_connection_route_keeps_old_behavior():
    from backend.api.part_auto_commands import scaffold
    from backend.core.corner_scaffold_policy import native_corner_links
    with hb.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            d = _native_connected_source(True)
            before = d.model_dump_json()
            with pytest.raises(ValueError, match='No complete scaffold route'):
                scaffold('auto-scaffold-seamed', d, corner_routing=7,
                         corner_connection_ids=[f.id for f in native_corner_links(d)])
            assert d.model_dump_json() == before
        finally:
            _skip_geometry.reset(token)


def test_version_rejects_unknown_and_boolean():
    for version in [True, 4, -1]:
        with pytest.raises(ValueError):
            with connection_routing_version(version):
                pass
