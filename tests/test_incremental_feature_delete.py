"""Native deletion keeps unaffected posed geometry and truthful replay."""
import pytest

from backend.api import headless_build as hb, state
from backend.api.crud import BundleRequest, create_bundle
from backend.api.part_edit_geometry import replacement_geometry
from backend.api.part_edit_preparation import prime
from backend.api.feature_multi_delete import DeleteFeaturesRequest, delete_features
from backend.core.design_geometry import _geometry_for_design, _compact_geometry_from_nucleotides
from backend.core.edit_geometry_dependencies import geometry_impact
from backend.core.models import Direction
from backend.core.validator import validate_design
from tests.test_corner_solved_reuse import native_corner  # noqa: F401


@pytest.fixture
def posed_part():
    with hb.scratch_session():
        create_bundle(BundleRequest(cells=[[0, 0], [0, 1]], length_bp=32, ligate_adjacent=False))
        source = state.get_or_404()
        hb.transform_cluster(source.cluster_transforms[0].id, translation=[10, 3, 2], log=True)
        yield state.get_or_404().model_copy(deep=True)


def test_nick_delete_updates_only_affected_posed_helices(posed_part):
    hid = posed_part.helices[0].id
    hb.nick(hid, 10, Direction.FORWARD)
    source = state.get_or_404()
    proof = prime(source)
    assert proof['status'] == 'verified'
    payload = delete_features(DeleteFeaturesRequest(targets=[{'index': len(source.feature_log) - 1}]))
    assert payload['geometry_update_kind'] == 'affected-helices'
    assert payload['changed_helix_ids'] == [hid]
    expected = [row for row in _geometry_for_design(state.get_or_404()) if row['helix_id'] == hid]
    assert payload['nucleotides_compact'] == _compact_geometry_from_nucleotides(expected)
    assert payload['straight_geometry_partial'] is True
    from backend.api.part_history_verification import verify_current_part
    assert verify_current_part()['status'] == 'verified'
    state.undo()
    assert state.get_or_404() == source


def test_sequence_only_never_calls_geometry(posed_part, monkeypatch):
    hb.assign_scaffold_sequence(custom_sequence='A' * 32, strand_id=posed_part.strands[0].id)
    after = state.get_or_404()
    def forbidden(*args, **kwargs):
        pytest.fail('Sequence-only history requested coordinate generation')
    monkeypatch.setattr('backend.api.part_edit_geometry._records', forbidden)
    impact = geometry_impact(posed_part, after)
    assert impact.appearance_only and impact.sequence_changed
    result = replacement_geometry(posed_part, after, validate_design(after))
    assert result['geometry_unchanged'] and result['appearance_changed']


def test_real_pose_change_does_not_reuse_positions(posed_part):
    hb.transform_cluster(posed_part.cluster_transforms[0].id, translation=[20, 0, 0], log=True)
    assert geometry_impact(posed_part, state.get_or_404()) is None


def test_delete_reuses_only_content_identical_history(posed_part):
    from backend.api.history_response_cache import body_digest, body_values
    hb.nick(posed_part.helices[0].id, 10, Direction.FORWARD)
    hb.nick(posed_part.helices[1].id, 10, Direction.FORWARD)
    source = state.get_or_404()
    assert prime(source)['status'] == 'verified'
    entries = source.model_dump()['feature_log']
    digests = {entry['id']: body_digest(entry) for entry in entries}
    response = delete_features(DeleteFeaturesRequest(
        targets=[{'index': len(entries) - 1, 'sub_index': 0}], history_body_digests=digests))
    reused = response['feature_log_reused_entry_ids']
    assert entries[0]['id'] in reused
    assert entries[-1]['id'] not in reused
    actual = state.get_or_404().model_dump()['feature_log']
    for sent, saved in zip(response['design']['feature_log'], actual):
        if sent['id'] not in reused:
            assert body_values(sent) == body_values(saved)


def test_open_prepares_once_without_mutating_document(posed_part, monkeypatch):
    from backend.api import part_edit_preparation as preparation
    before, revision = state.get_design_with_revision()
    saved = before.model_dump_json()
    calls = []
    original = preparation.prime
    def measured(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)
    monkeypatch.setattr(preparation, 'prime', measured)
    preparation.prepare_current()
    preparation.prepare_current()
    assert len(calls) == 1
    assert state.get_design_with_revision() == (before, revision)
    assert before.model_dump_json() == saved


def test_primed_tail_deletion_reuses_executed_tip_and_boundary(posed_part, monkeypatch):
    from backend.core.part_replay_cache import ReplayChain
    hb.nick(posed_part.helices[0].id, 10, Direction.FORWARD)
    hb.nick(posed_part.helices[1].id, 10, Direction.FORWARD)
    source = state.get_or_404()
    assert prime(source)['status'] == 'verified'
    def forbidden(*args, **kwargs):
        pytest.fail('Complete executed boundary/tip must avoid intermediate replay copies')
    monkeypatch.setattr(ReplayChain, 'run', forbidden)
    payload = delete_features(DeleteFeaturesRequest(targets=[{'index': len(source.feature_log)-1}]))
    assert payload['geometry_update_kind'] == 'affected-helices'


def test_preparation_cannot_authorize_tampered_source(posed_part):
    from backend.core.part_replay_cache import clear
    from backend.api.part_recipe_edit import prepare_change
    from fastapi import HTTPException
    clear()
    assert prime(posed_part)['status'] == 'verified'
    # Deliberately invalid input to the proof gate, never authored/published.
    damaged = posed_part.model_copy(deep=True)
    damaged.helices[0].length_bp += 1
    with pytest.raises(HTTPException) as error:
        prepare_change(damaged, damaged, len(damaged.feature_log) - 1, lambda: None)
    assert error.value.status_code == 409


@pytest.mark.slow
def test_remote_nick_reuses_exact_solved_corner(native_corner, monkeypatch):  # noqa: F811
    native_corner = native_corner.model_copy(deep=True)
    from backend.core import corner_seam_projection as projection
    from backend.core.corner_seam_placement import corner_insert_links
    from backend.api.part_edit_geometry import _records
    links = corner_insert_links(native_corner)
    projection._projection(native_corner, links)
    hid = links[0].three_prime_helix_id
    # Use an occupied interior position remote from the recorded seam.
    domain = next(d for s in native_corner.strands for d in s.domains
                  if d.helix_id == hid and d.direction == Direction.FORWARD and d.end_bp - d.start_bp > 4)
    hb.nick(hid, domain.start_bp + 2, Direction.FORWARD)
    after = state.get_or_404()
    def forbidden(*args, **kwargs):
        pytest.fail('Local routing must not fit a Corner')
    monkeypatch.setattr('backend.api.corner_projection_worker.CornerProjectionWorker', forbidden)
    impact = geometry_impact(native_corner, after)
    assert impact is not None and hid in impact.helices
    records = _records(native_corner, after, impact.helices)
    assert records is not None, projection.export_projection(native_corner)
    expected = [n for n in _geometry_for_design(after) if n['helix_id'] in impact.helices]
    assert records == expected
    assert projection.export_projection(after)[1:] == projection.export_projection(native_corner)[1:]
    projection.clear_projection_cache()
    monkeypatch.setattr(projection, 'prepare_cached_projection', lambda _: False)
    assert _records(native_corner, after, impact.helices) is None
