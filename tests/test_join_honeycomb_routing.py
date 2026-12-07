"""Native HC Join → Autoscaffold acceptance, refusal and process replay."""
import pytest
from fastapi import HTTPException

from backend.api import headless_build as hb, state
from backend.api.doc_context import _skip_geometry
from backend.api.headless_join import EndToSide
from backend.api.part_proof_commands import dependencies, execute
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import assess_part_history
from scripts.benchmark_join_honeycomb_routing import routing_checks
from tests.test_join_honeycomb import native_source


def joined(angle=90):
    _, host, stem = native_source()
    join = (EndToSide().select_side_cluster(host).select_side('hc-0')
            .select_end_cluster(stem).select_end('end').set_corner_depth(.5)
            .set_attachment_bp(48).set_rotation_deg(180).set_intersection_angle(angle))
    join.select_arrangement(join.arrangements()['arrangements'][0]['id'])
    report = join.preview()
    assert report['valid'], report.get('errors')
    assert report['geometry']['join_clashes'] == report['geometry']['ring_piercings'] == 0
    join.apply()
    return state.get_or_404().model_copy(deep=True)


@pytest.mark.slow
def test_native_seamed_acceptance_and_seamless_atomic_explanation():
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.HONEYCOMB):
            before = joined()
            after = hb.auto_scaffold()
            checks = routing_checks(before, after, 'seamed')
            assert checks['scaffold_count'] == 1 and checks['coverage_complete']
            assert checks['forced_edges_preserved'] and checks['staples_preserved'] and checks['poses_preserved']
            assert checks['missing_occupied_sites'] == 0
            assert not checks['junction_errors'] and not checks['end_clearance_errors']
            assert after.feature_log[-1].params['join_geometry_validation'] == 1
            reopened = Design.model_validate_json(after.model_dump_json())
            assert assess_part_history(reopened, execute=execute, dependencies=dependencies)['status'] == 'verified'
            # Test the original joined input independently of prior cap extension.
            state.load_design(before)
            snapshot, undo = before.model_dump_json(), state.undo_depth()
            with pytest.raises(HTTPException) as error:
                hb.auto_scaffold(seamless=True)
            assert error.value.status_code == 422
            assert 'end-only routing is infeasible' in error.value.detail
            assert 'separate scaffold loop through helices' in error.value.detail
            assert state.get_or_404().model_dump_json() == snapshot
            assert state.undo_depth() == undo
            # Recording from a historical cursor currently leaves an unverified
            # history. Refuse that request atomically until back at Latest.
            historical = before.copy_with(feature_log=after.feature_log,
                feature_log_cursor=len(before.feature_log)-1, feature_log_sub_cursor=None)
            state.load_design(historical)
            snapshot, undo = state.get_or_404().model_dump_json(), state.undo_depth()
            with pytest.raises(HTTPException, match='Return to the latest feature'):
                hb.auto_scaffold()
            assert state.get_or_404().model_dump_json() == snapshot
            assert state.undo_depth() == undo
    finally:
        _skip_geometry.reset(token)


@pytest.mark.slow
def test_native_seamed_preserves_reviewed_corners_and_replays_cold(monkeypatch, tmp_path):
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.HONEYCOMB):
            before = joined(120)
            import numpy as np
            from backend.core.atomistic import build_atomistic_model
            from backend.core.scaffold_corner_preservation import clear_cache, identity, membership
            from backend.core.corner_seam_projection import _projection_key
            from experiments.hc_scaffold_candidates import reuse_solved, measure, points
            donor = build_atomistic_model(before)
            # Legacy placement remains a red regression control, with identical
            # topology and IDs supplied by the real newly recorded command.
            after = hb.auto_scaffold()
            assert after.feature_log[-1].params['join_corner_preservation'] == 1
            old_entry = after.feature_log[-1].model_copy(update={'params': {
                k: v for k, v in after.feature_log[-1].params.items() if k != 'join_corner_preservation'}})
            old = after.copy_with(feature_log=[*after.feature_log[:-1], old_entry])
            current = build_atomistic_model(old)
            assert measure(old, current)['ring_piercings'] > 0
            oracle, _ = reuse_solved(before, donor, after, current)
            actual = build_atomistic_model(after)
            assert np.array_equal(points(actual), points(oracle))
            checks = measure(after, actual, current)
            assert checks['clashes'] == checks['ring_piercings'] == checks['new_bonds_over_0_200nm'] == 0
            assert _projection_key(after) != _projection_key(old)
            from backend.api.display_result_cache import DisplayResult
            from backend.library import corner_runtime_store as cache
            assert DisplayResult(after).key != DisplayResult(old).key
            assert cache.key_for(after) != cache.key_for(old)
            # Full's landmarks and a scaffold-only surface use the same guarded atoms.
            from backend.core.corner_seam_projection import _projection, _project_model
            from backend.core.corner_seam_placement import corner_insert_links
            links = corner_insert_links(after)
            assert _projection(after, links) == _project_model(actual, links)
            partial = build_atomistic_model(after, _emit_strand_ids={after.scaffolds()[0].id})
            owned = {identity(actual.atoms[i]) for _, _, ids in membership(after, actual) for i in ids}
            full_points = {identity(a): (a.x, a.y, a.z) for a in actual.atoms}
            assert all((a.x, a.y, a.z) == full_points[identity(a)] for a in partial.atoms if identity(a) in owned)
            # A displaced rigid anchor must disqualify its whole corner, even if
            # atom labels still match. This is a derived-model fault injection.
            from copy import deepcopy
            from backend.core import scaffold_corner_preservation as preservation
            donor_rows = preservation._donor(after, preservation.source_key(after))
            altered = deepcopy(current)
            _, ids, movable = next(membership(after, altered))
            anchor = min(ids - movable)
            altered.atoms[anchor].x += .01
            moved = preservation._copy_matching(after, altered, donor_rows)
            assert not set(moved) & movable
            # A bad donor in a formerly failing case must not bypass final checks
            # or mutate live history/undo. Put one proposed movable atom atop a
            # distant base atom to exercise the whole-model collision safeguard.
            broken = deepcopy(donor_rows)
            link, ids, movable = next(membership(after, current))
            far = next(a for a in current.atoms if a.serial not in ids and a.name == 'N1')
            key = identity(current.atoms[min(movable)])
            broken[link.id][1][key] = far.x, far.y, far.z
            state.load_design(before)
            snapshot, undo = state.get_or_404().model_dump_json(), state.undo_depth()
            from unittest.mock import patch
            with patch.object(preservation, '_donor', return_value=broken):
                with pytest.raises(HTTPException, match='ring piercings'):
                    hb.auto_scaffold()
            assert state.get_or_404().model_dump_json() == snapshot
            assert state.undo_depth() == undo
            # Discard process-local donor data: saved commands must suffice.
            clear_cache()
            reopened = Design.model_validate_json(after.model_dump_json())
            def reject_cached_corner(design):
                assert not corner_insert_links(design), 'Donors must use the recorded native fitter'
                return None
            with patch('backend.library.corner_runtime_store.validated_model', side_effect=reject_cached_corner):
                assert np.array_equal(points(build_atomistic_model(reopened)), points(actual))
            assert assess_part_history(reopened, execute=execute, dependencies=dependencies)['status'] == 'verified'
            # Background/full display must neither reuse a legacy cache entry
            # nor send the preserved model through a different Corner fitter.
            monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
            from backend.api import corner_background as jobs
            from backend.api.corner_background_geometry import geometry
            from backend.api.corner_background_worker import evaluate
            expected = geometry(after, actual)
            with patch.object(jobs, 'ensure', return_value=cache.key_for(after)):
                provisional = jobs.display(after)
            assert provisional['nucleotides'] == expected['nucleotides']
            # A cold display projects the identical approved atoms in a bounded
            # worker instead of blocking fine edits with local atom construction.
            from backend.core.corner_seam_projection import clear_projection_cache
            clear_projection_cache()
            with patch.object(jobs, 'ensure', return_value=cache.key_for(after)), patch(
                'backend.core.atomistic_cache.build_atomistic_model_cached',
                side_effect=AssertionError('Atom construction on the API server'),
            ):
                projected = jobs.display(after)
            assert projected['nucleotides'] == expected['nucleotides']
            with patch('backend.api.corner_library_preview.run', side_effect=AssertionError('Alternate fitter')):
                result = evaluate(after, cache.key_for(after))
            assert result['corner_status'] == 'validated'
            cached = cache.load(cache.key_for(after))
            assert cached['validation_scope'] == 'hc-autoscaffold-guarded-v1'
            assert cached['geometry'] == expected
            assert np.array_equal(points(cache.validated_model(after)), points(actual))
            jobs.require_validated(after)
            # The legacy command is still rejected atomically by its existing gate.
            state.load_design(before)
            snapshot, undo = state.get_or_404().model_dump_json(), state.undo_depth()
            from backend.api.routes_scaffold_routing import _run_auto_scaffold_with_feature_log
            from unittest.mock import patch
            with patch('backend.api.routes_scaffold_routing._routing_params', return_value=old_entry.params):
                with pytest.raises(HTTPException, match='ring piercings'):
                    _run_auto_scaffold_with_feature_log('auto-scaffold-seamed', 'Auto-scaffold (seamed)', {})
            assert state.get_or_404().model_dump_json() == snapshot
            assert state.undo_depth() == undo
    finally:
        _skip_geometry.reset(token)


def test_legacy_replay_does_not_acquire_a_new_geometry_gate(monkeypatch):
    from backend.api import part_auto_commands as commands
    seen = []
    monkeypatch.setattr(commands, 'scaffold', lambda kind, design, **kw: (seen.append(kw), None))
    commands.build('auto-scaffold-seamed', None, {'corner_routing': 7})
    commands.build('auto-scaffold-seamed', None, {'corner_routing': 7, 'join_geometry_validation': 1, 'join_corner_preservation': 1})
    assert [row['join_geometry_validation'] for row in seen] == [0, 1]
    assert [row['join_corner_preservation'] for row in seen] == [0, 1]


@pytest.mark.parametrize('seamless', [False, True])
def test_unjoined_hc_six_helix_beams_are_positive_routing_controls(seamless):
    from backend.core.crossover_positions import scaffold_seam_positions
    from backend.core.topology_integrity import occupancy_errors, junction_errors
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.HONEYCOMB):
            before, _, _ = native_source('hex')
            after = hb.auto_scaffold(seamless=seamless)
            scaffolds = [s for s in after.scaffolds() if not s.is_reference]
            assert len(scaffolds) == 2  # the independent beams have not been joined
            assert all(len({d.helix_id for d in s.domains}) == 6 for s in scaffolds)
            assert bool(scaffold_seam_positions(after)) != seamless
            assert not occupancy_errors(after) and not junction_errors(after)
            assert after.forced_ligations == before.forced_ligations
            assert 'join_geometry_validation' not in after.feature_log[-1].params
            assert assess_part_history(after, execute=execute, dependencies=dependencies)['status'] == 'verified'
    finally:
        _skip_geometry.reset(token)
