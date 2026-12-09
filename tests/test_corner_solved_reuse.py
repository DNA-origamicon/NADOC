"""Native edits reuse placement without inheriting an environment certificate."""
import numpy as np
import pytest

from backend.api import headless_build as hb, state
from backend.api.crud import (create_design, CreateDesignRequest, strand_end_resize,
    StrandEndResizeRequest, StrandEndResizeEntry, patch_forced_ligation_extra_bases,
    CrossoverExtraBasesRequest)
from backend.api.doc_context import _skip_geometry
from backend.api.routes_corner import create_corner, CreateCornerRequest
from backend.core.models import Design, LatticeType
from backend.core import corner_solved_projection as solved
from backend.core import corner_seam_projection as projection
from backend.core import scaffold_corner_preservation as preservation
from backend.library import corner_runtime_store as runtime


@pytest.fixture
def native_corner():
    with hb.scratch_session(LatticeType.SQUARE):
        token = _skip_geometry.set(True)
        try:
            create_design(CreateDesignRequest(name='Solved reuse', lattice_type=LatticeType.SQUARE))
            hb.extrude_segment([(r, c) for r in range(2) for c in range(2)], 96, 0,
                               ligate_adjacent=False)
            d = state.get_or_404()
            create_corner(CreateCornerRequest(cluster_id=d.cluster_transforms[0].id,
                position_bp=48, angle_deg=90, direction_deg=0,
                expected_design_id=d.id, expected_revision=state.revision()))
            yield state.get_or_404()
        finally:
            _skip_geometry.reset(token)


def resize_remote_end():
    s = state.get_or_404().scaffolds()[0]
    d = s.domains[0]
    strand_end_resize(StrandEndResizeRequest(entries=[StrandEndResizeEntry(
        strand_id=s.id, helix_id=d.helix_id, end='5p', delta_bp=-1)], refit='touched'))
    result = state.get_or_404()
    edited = next(row for row in result.strands if row.id == s.id)
    assert edited.domains[0].start_bp == d.start_bp - 1
    return result


@pytest.mark.slow
def test_native_resize_sequence_routing_and_reopen_skip_projection_worker(native_corner, monkeypatch):
    from backend.api import corner_background as jobs
    from backend.core.corner_seam_placement import corner_insert_links
    original = projection._projection(native_corner, corner_insert_links(native_corner))
    old_key = solved.key_for(native_corner)
    runtime.save(runtime.key_for(native_corner), {'status': 'issues', 'retryable': False,
                                                'detail': 'Existing review finding'})
    d = resize_remote_end()
    assert solved.key_for(d) == old_key
    for s in list(d.scaffolds()):
        hb.assign_scaffold_sequence(custom_sequence='ACGT' * 100, strand_id=s.id)
    hb.assign_staple_sequences()
    hb.auto_break()
    d = state.get_or_404()
    assert solved.key_for(d) == old_key
    d = Design.model_validate_json(d.model_dump_json())
    projection.clear_projection_cache()
    assert solved.lookup(d)[0] == original
    def forbidden(*args, **kwargs):
        pytest.fail('Unrelated edit requested a Corner fit/worker')
    monkeypatch.setattr('backend.api.corner_projection_worker.CornerProjectionWorker', forbidden)
    monkeypatch.setattr('backend.api.corner_background.Thread', forbidden)
    from backend.api.corner_projection_worker import prepare_corner_display_pair
    prepare_corner_display_pair(d, include_straight=False)
    key = jobs.ensure(d)
    value = runtime.load(key)
    assert value['status'] == 'issues' and not value['retryable']
    assert value['validation_scope'] == 'preserved-placement-only-v1'
    assert 'Existing review finding' in value['detail']
    assert 'geometry' not in value  # Never return a stale whole-scene packet.
    assert projection._projection(d, corner_insert_links(d)) == original
    # A previously passed environment is not a certificate for a changed one.
    runtime.save(solved.lookup(d)[1], {'status': 'validated'})
    newer = resize_remote_end()
    new_key = jobs.ensure(newer)
    value = runtime.load(new_key)
    from backend.api.corner_completion import native_complete
    assert value['status'] == 'complete' and not native_complete(value), value
    requests = []
    monkeypatch.setattr(jobs, 'ensure', lambda *a, **kw: requests.append(kw))
    advisory = jobs.geometry_review_advisory(newer)
    assert advisory['status'] == 'complete' and advisory['advisory']
    assert requests == []


def test_explicit_junction_length_and_pose_changes_invalidate(native_corner):
    key = solved.key_for(native_corner)
    link = native_corner.forced_ligations[0]
    patch_forced_ligation_extra_bases(link.id, CrossoverExtraBasesRequest(sequence=link.extra_bases + 'T'))
    assert solved.key_for(state.get_or_404()) != key
    state.load_design(native_corner)
    c = native_corner.cluster_transforms[0]
    hb.transform_cluster(c.id, translation=[c.translation[0] + 1, *c.translation[1:]], log=True)
    assert solved.key_for(state.get_or_404()) != key


@pytest.mark.slow
@pytest.mark.parametrize("insert_chemistry", [False, True])
def test_skip_fit_matches_previous_fit_then_restore_exactly(native_corner, monkeypatch, insert_chemistry):
    from backend.core.atomistic import build_atomistic_model
    from backend.core import corner_seam_closure
    d = resize_remote_end()
    for s in list(d.scaffolds()):
        hb.assign_scaffold_sequence(custom_sequence='ACGT' * 100, strand_id=s.id)
    hb.assign_staple_sequences()
    for link in (list(state.get_or_404().forced_ligations) if insert_chemistry else []):
        sequence = ('ACGT' * (len(link.extra_bases) + 1))[:len(link.extra_bases)]
        patch_forced_ligation_extra_bases(link.id, CrossoverExtraBasesRequest(sequence=sequence))
    d = state.get_or_404()
    # Cold source replay is the original construction authority; warm it once.
    key = preservation.source_key(d)
    donor = preservation._donor(d, key)
    preservation.clear_cache()
    with monkeypatch.context() as patch:
        def no_replay(*args, **kwargs):
            pytest.fail('Saved native solution unnecessarily replayed/refitted')
        patch.setattr('backend.api.part_proof_commands.execute', no_replay)
        persisted = preservation._donor(d, key)
    assert donor.keys() == persisted.keys()
    for link in donor:
        assert donor[link][:3] == persisted[link][:3]
        np.testing.assert_array_equal(donor[link][3], persisted[link][3])
    original = corner_seam_closure.close_component
    calls = []
    def count(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(corner_seam_closure, 'close_component', count)
    before = d.model_dump_json()
    fast = build_atomistic_model(d, _corner_runtime_cache=False)
    assert calls == []
    monkeypatch.setattr(preservation, 'restore_before_fit', lambda *args: False)
    baseline = build_atomistic_model(d, _corner_runtime_cache=False)
    assert calls
    assert [preservation.identity(a) for a in fast.atoms] == [preservation.identity(a) for a in baseline.atoms]
    xyz = lambda model, predicate: [[a.x, a.y, a.z] for a in model.atoms if predicate(a)]
    # New base templates pass through an independently fitted sugar-frame map;
    # roundoff is ~1e-14 nm. The retained backbone must still be bit-identical.
    np.testing.assert_array_equal(xyz(fast, lambda a: a.name in preservation._BACKBONE),
                                  xyz(baseline, lambda a: a.name in preservation._BACKBONE))
    if insert_chemistry:
        np.testing.assert_allclose(xyz(fast, lambda a: True), xyz(baseline, lambda a: True),
                                   rtol=0, atol=1e-12)
    else:
        np.testing.assert_array_equal(xyz(fast, lambda a: True), xyz(baseline, lambda a: True))
    assert fast.bonds == baseline.bonds and d.model_dump_json() == before


def test_donor_cache_accepts_native_numpy_coordinates(native_corner):
    from backend.core.corner_donor_store import save, load
    link = native_corner.forced_ligations[0]
    identity = (1, 2, 'FORWARD', 'P', '', None, None, 'DT')
    rows = {link.id: (link, {identity: (np.float64(1), np.float64(2), np.float64(3))},
                     {identity}, np.zeros((6, 3)))}
    save('numpy-coordinate-test', rows)
    result = load('numpy-coordinate-test')
    assert result[link.id][1][identity] == (1, 2, 3)
