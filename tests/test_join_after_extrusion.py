"""Two independent extrusions → End to side placement → one scaffold."""

import pytest

from backend.api import headless_build as hb, state
from backend.api.doc_context import _skip_geometry
from backend.api.headless_join import EndToSide
from backend.api.part_proof_commands import dependencies, execute
from backend.core.models import LatticeType
from backend.core.part_history_contract import assess_part_history
from backend.core.scaffold_safety import _has_backbone_edge
from backend.core.topology_integrity import forced_edge
from scripts.audit_corner_routing import metrics


@pytest.mark.slow
@pytest.mark.parametrize('seamless', [False, True])
def test_join_positions_automatic_clusters_then_scaffold_covers_both(seamless, monkeypatch):
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.SQUARE):
            d = hb.create_bundle([(r, c) for r in range(4) for c in range(4)], 96,
                                 lattice=LatticeType.SQUARE, name='__e2e__join_after_extrusion')
            assert len(d.cluster_transforms) == 1
            side = d.cluster_transforms[0].id
            hb.rename_cluster(side, 'Crossbar')
            d = hb.extrude_segment([(r + 6, c) for r in range(4) for c in range(4)], 64, 0)
            assert len(d.cluster_transforms) == 2
            end = next(c.id for c in d.cluster_transforms if c.id != side)
            d = hb.rename_cluster(end, 'Stem')
            assert [c.name for c in d.cluster_transforms] == ['Crossbar', 'Stem']
            assert all(len(c.helix_ids) == 16 and c.translation == [0, 0, 0]
                       and c.rotation == [0, 0, 0, 1] for c in d.cluster_transforms)
            assert [f.source for f in d.feature_log if f.feature_type == 'cluster_op'] == ['rename', 'rename']
            join = (EndToSide().select_side_cluster(side).select_side('row-')
                    .select_end_cluster(end).select_end('end')
                    .set_corner_depth(1).set_attachment_bp(48))
            checked = join.preview()
            assert checked['valid'], checked.get('errors')
            assert checked['geometry']['ring_piercings'] == 0
            assert checked['geometry']['join_clashes'] == 0
            assert checked['prepared_geometry'] is True
            packet = checked['native_preview']
            assert packet['geometry_validated'] and not packet['provisional']
            # End to side uses canonical construction offsets with native
            # fitting; it no longer launches the exact atom-lookup worker.
            assert checked['corner_library']['status'] == 'native'
            assert checked['corner_library']['lookup_attempted'] is False
            assert all(cut['canonical_offsets']['table_sha256'] for cut in checked['cuts'])
            # Apply must return exactly the displayed solution, without starting
            # another solver. Preview already executed/replayed the native command;
            # Apply records that exact proposal through normal feature recording.
            def unexpected(*args, **kwargs):
                pytest.fail('Apply rebuilt geometry instead of using its checked preview')
            with monkeypatch.context() as patch:
                patch.setattr('backend.api.crud._design_response_with_geometry', unexpected)
                patch.setattr('backend.api.part_corner_join_commands.propose', unexpected)
                patch.setattr('backend.api.part_corner_join_commands.recorded_candidate', unexpected)
                include = _skip_geometry.set(False)
                try:
                    applied = join.apply()
                finally:
                    _skip_geometry.reset(include)
            assert applied['join']['reused_preview_geometry'] is True
            import orjson
            for key in ('nucleotides', 'helix_axes', 'straight_positions_by_helix', 'straight_helix_axes'):
                assert orjson.dumps(applied[key]) == orjson.dumps(packet[key], option=orjson.OPT_SERIALIZE_NUMPY)
            before = state.get_or_404().model_copy(deep=True)
            assert next(c for c in before.cluster_transforms if c.id == end).rotation != [0, 0, 0, 1]
            after = hb.auto_scaffold(seamless=seamless)
            measured = metrics(after, before)
            assert measured['scaffold_strands'] == 1
            assert measured['missing_occupied_sites'] == 0
            assert measured['validation_errors'] == []
            assert after.forced_ligations == before.forced_ligations
            assert all(_has_backbone_edge(after, forced_edge(link)) for link in before.forced_ligations)
            assert after.cluster_transforms == before.cluster_transforms
            assert [s for s in after.strands if not s.is_scaffold] == [s for s in before.strands if not s.is_scaffold]
            assert {d.helix_id for d in after.scaffolds()[0].domains} == {h.id for h in after.helices}
            assert [getattr(f, 'op_kind', f.feature_type) for f in after.feature_log] == [
                'bundle-create', 'cluster_op', 'extrude-segment', 'cluster_op',
                'cluster-join', 'auto-scaffold-seamless' if seamless else 'auto-scaffold-seamed']
            assert set(after.feature_log[-1].params['corner_connection_ids']) == {l.id for l in before.forced_ligations}
            proof = assess_part_history(after, execute=execute, dependencies=dependencies)
            assert proof['status'] == 'verified', proof
    finally:
        _skip_geometry.reset(token)
