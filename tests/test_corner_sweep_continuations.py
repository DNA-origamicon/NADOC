"""A native Corner must not erase an attached Sweep's backbone provenance."""
from backend.api import headless_build as hb, state
from backend.api.crud import create_design, CreateDesignRequest
from backend.api.doc_context import _skip_geometry
from backend.api.routes_corner import create_corner, CreateCornerRequest
from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.corner_sweep_continuations import attachment_sources
from backend.core.models import Design, LatticeType
from backend.core.topology_integrity import junction_errors


def test_recorded_corner_retains_sweep_backbones_after_save_reopen():
    with hb.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            create_design(CreateDesignRequest(name='Corner continuation', lattice_type=LatticeType.SQUARE))
            cells = [(r, c) for r in range(2) for c in range(4)]
            hb.extrude_segment(cells, 70, 0, ligate_adjacent=False)
            source = state.get_or_404()
            assert attachment_sources(source) == {}
            hb.sweep(cells, [[0, 0, 0], [0, 0, 45]],
                     source_helix_id=source.helices[0].id, source_end='end', ligate_adjacent=False)
            source = state.get_or_404()
            expected = backbone_continuation_edges(source)
            assert len(expected) == 16
            assert junction_errors(source) == []
            create_corner(CreateCornerRequest(cluster_id=source.cluster_transforms[0].id,
                position_bp=130, angle_deg=90, direction_deg=0,
                expected_design_id=source.id, expected_revision=state.revision()))
            cornered = state.get_or_404()
            assert backbone_continuation_edges(cornered) == expected
            assert junction_errors(cornered) == []
            assert len(cornered.forced_ligations) == 16
            reopened = Design.model_validate_json(cornered.model_dump_json())
            assert backbone_continuation_edges(reopened) == expected
            assert junction_errors(reopened) == []
            # Recognition is read-only, including every recorded construction input.
            before = reopened.model_dump_json()
            attachment_sources(reopened)
            assert reopened.model_dump_json() == before
        finally:
            _skip_geometry.reset(token)


def test_autoscaffold_preserves_reference_corner_junctions():
    from backend.api.crud import patch_strands_reference, BulkReferenceRequest
    with hb.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            create_design(CreateDesignRequest(name='Scoped routing', lattice_type=LatticeType.SQUARE))
            hb.extrude_segment([(r, c) for r in range(2) for c in range(4)], 168, 0,
                               ligate_adjacent=False)
            d = state.get_or_404()
            create_corner(CreateCornerRequest(cluster_id=d.cluster_transforms[0].id,
                position_bp=84, angle_deg=90, direction_deg=0,
                expected_design_id=d.id, expected_revision=state.revision()))
            ids = [s.id for s in state.get_or_404().strands]
            patch_strands_reference(BulkReferenceRequest(strand_ids=ids, is_reference=True))
            references = {s.id: s.model_dump() for s in state.get_or_404().strands}
            links = list(state.get_or_404().forced_ligations)
            hb.extrude_segment([(r, c) for r in range(2) for c in range(12, 16)], 126, 0,
                               ligate_adjacent=False)
            hb.auto_scaffold()
            d = state.get_or_404()
            assert len([s for s in d.scaffolds() if not s.is_reference]) == 1
            assert {s.id: s.model_dump() for s in d.strands if s.is_reference} == references
            assert d.forced_ligations == links
            patch_strands_reference(BulkReferenceRequest(strand_ids=ids, is_reference=False))
            assert junction_errors(state.get_or_404()) == []
        finally:
            _skip_geometry.reset(token)
