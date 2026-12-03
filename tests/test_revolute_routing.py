"""Revolute, scaffold, staple, periodic connectors and loops remain independent commands."""
import math
import pytest
from fastapi.testclient import TestClient
from backend.api import state, part_proof_commands
from backend.api.main import app
from backend.core.part_history_contract import create_empty_part, assess_part_history
from backend.core.models import Design
from backend.core.constants import BDNA_RISE_PER_BP as RISE

CELLS = [(0, 1), (1, 1), (1, 2), (1, 3), (0, 3), (0, 2)]


def verify(design):
    proof = assess_part_history(design, execute=part_proof_commands.execute, dependencies=part_proof_commands.dependencies)
    assert proof['status'] == 'verified', proof


def command(client, path, body=None, status=200):
    response = client.post('/api/design/' + path, json=body)
    assert response.status_code == status, response.text
    return response.json()


def verify_polymerization_staples(before, after):
    """Each seam is an actual two-domain antiparallel staple across both caps."""
    from backend.core.polymer_router import _bare_end_runs, _scaffold_dir_by_helix
    ends = _bare_end_runs(before)
    scaffold_directions = _scaffold_dir_by_helix(before)
    old_ids = {s.id for s in before.strands}
    added = [s for s in after.strands if s.id not in old_ids]
    seams = [f for f in after.forced_ligations if f.is_periodic_seam]
    assert len(added) == len(seams) == len(before.helices)
    assert after.scaffolds() == before.scaffolds()
    assert after.extensions == before.extensions
    for seam in seams:
        hid = seam.three_prime_helix_id
        assert seam.five_prime_helix_id == hid
        carriers = [s for s in added if len(s.domains) == 2 and all(d.helix_id == hid for d in s.domains)]
        assert len(carriers) == 1
        strand = carriers[0]
        assert not strand.is_scaffold
        assert strand.notes == 'polymerization connector'
        donor, acceptor = strand.domains
        assert (donor.end_bp, donor.direction) == (seam.three_prime_bp, seam.three_prime_direction)
        assert (acceptor.start_bp, acceptor.direction) == (seam.five_prime_bp, seam.five_prime_direction)
        assert all(d.direction != scaffold_directions[hid] for d in strand.domains)
        ranges = {(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp)) for d in strand.domains}
        assert ranges == {ends[hid].near, ends[hid].far}
        assert {seam.three_prime_bp, seam.five_prime_bp} == {ends[hid].near[0], ends[hid].far[1]}


@pytest.mark.parametrize('plane', ['XY', 'XZ', 'YZ'])
@pytest.mark.parametrize('lattice', ['HONEYCOMB', 'SQUARE'])
def test_separate_commands_and_history(plane, lattice):
    state.load_design(create_empty_part('Separate Revolute routing', lattice))
    client = TestClient(app)
    cells = CELLS if lattice == 'HONEYCOMB' else [(r,c) for r in range(2) for c in range(3)]
    command(client, 'revolute', dict(cells=cells, plane=plane, radius_nm=20), 201)
    initial = state.get_or_404().model_copy(deep=True)
    assert len(initial.scaffolds()) == 6
    assert not initial.forced_ligations
    assert not any(h.loop_skips for h in initial.helices)
    assert 'routing' not in initial.feature_log[0].params
    staples = [s for s in initial.strands if not s.is_scaffold]
    response = command(client, 'auto-scaffold-seamed')
    routed = state.get_or_404().model_copy(deep=True)
    assert len(routed.scaffolds()) == 1
    assert [s for s in routed.strands if not s.is_scaffold] == staples
    assert not routed.forced_ligations
    assert not any(h.loop_skips for h in routed.helices)
    assert response['revolute_adjustments']
    span = response['revolute_adjustments'][0]['repeat_span_bp']
    assert routed.deformations[0].params.curvature_deg_per_bp == pytest.approx(360 / span)
    assert response['revolute_adjustments'][0]['realized_radius_nm'] == pytest.approx(span*RISE/(2*math.pi))
    verify(routed)
    command(client, 'undo')
    assert state.get_or_404().deformations == initial.deformations
    command(client, 'redo')
    assert state.get_or_404().deformations == routed.deformations
    command(client, 'full-autostaple', {})
    stapled = state.get_or_404().model_copy(deep=True)
    assert stapled.scaffolds() == routed.scaffolds() or [s.domains for s in stapled.scaffolds()] == [s.domains for s in routed.scaffolds()]
    assert not stapled.forced_ligations
    assert not any(h.loop_skips for h in stapled.helices)
    command(client, 'route-for-polymerization', {'revolute_only': True})
    periodic = state.get_or_404().model_copy(deep=True)
    verify_polymerization_staples(stapled, periodic)
    command(client, 'loop-skip/apply-deformations')
    final = Design.model_validate_json(state.get_or_404().model_dump_json())
    assert [e.op_kind for e in final.feature_log] == [
        'revolute', 'auto-scaffold-seamed', 'full-autostaple', 'route-for-polymerization', 'apply-loop-skips']
    assert any(h.loop_skips for h in final.helices)
    assert final.deformations == routed.deformations
    verify(final)
    from backend.core.revolute_routing import routing_report
    report = routing_report(final, span*RISE/(2*math.pi), 360, routed=True)
    # Full Autostaple assigns sequences. Changing nucleotide counts afterward
    # requires the ordinary separate sequence-assignment operations.
    assert all('sequence length' in issue for issue in report['errors']), report
    command(client, 'assign-scaffold-sequence', {})
    command(client, 'assign-staple-sequences', {})
    final = state.get_or_404()
    report = routing_report(final, span*RISE/(2*math.pi), 360, routed=True)
    assert not report['errors'], report
    assert report['bond_review']['geometry']['complete']
    assert len(report['seam_measurements']) == 6
    verify(final)
    command(client, 'undo')  # staple sequences
    command(client, 'undo')  # scaffold sequence
    command(client, 'undo')
    assert not any(h.loop_skips for h in state.get_or_404().helices)
    assert state.get_or_404().forced_ligations == periodic.forced_ligations
    command(client, 'undo')
    assert not state.get_or_404().forced_ligations
    assert state.get_or_404().deformations == routed.deformations


def test_partial_revolute_keeps_its_authored_bend_on_autoscaffold():
    state.load_design(create_empty_part('Partial routing', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20, degrees=120), 201)
    initial = state.get_or_404().model_copy(deep=True)
    command(client, 'auto-scaffold-seamed')
    assert state.get_or_404().deformations == initial.deformations
    assert not state.get_or_404().forced_ligations
    verify(state.get_or_404())


def test_combined_authoring_is_rejected_atomically():
    state.load_design(create_empty_part('No combined route', 'HONEYCOMB'))
    client = TestClient(app)
    before = state.get_or_404().model_dump_json()
    body = dict(cells=CELLS, radius_nm=20, routing='existing-periodic-v1')
    for path in ['revolute/preview', 'revolute']:
        response = client.post('/api/design/' + path, json=body)
        assert response.status_code == 422
        assert 'separate operations' in response.text
        assert state.get_or_404().model_dump_json() == before


def test_seamless_refusal_is_atomic_for_full_ring():
    state.load_design(create_empty_part('Matched ends required', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    before = state.get_or_404().model_dump_json()
    response = client.post('/api/design/auto-scaffold-seamless')
    assert response.status_code == 422
    assert 'matched periodic ends' in response.text
    assert state.get_or_404().model_dump_json() == before


def test_reroute_is_idempotent_before_periodic_connectors():
    state.load_design(create_empty_part('Re-route', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    command(client, 'auto-scaffold-seamed')
    before = state.get_or_404().model_copy(deep=True)
    command(client, 'auto-scaffold-seamed')
    assert state.get_or_404().helices == before.helices
    assert state.get_or_404().deformations == before.deformations
    verify(state.get_or_404())


def test_seek_restores_scaffold_owned_span_and_legacy_builder_does_not_change_it():
    from backend.api.part_auto_commands import scaffold
    state.load_design(create_empty_part('Span history', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    initial = state.get_or_404().model_copy(deep=True)
    legacy, _ = scaffold('auto-scaffold-seamed', initial, history_seed='00000000-0000-0000-0000-000000000001')
    assert legacy.deformations == initial.deformations
    command(client, 'auto-scaffold-seamed')
    routed = state.get_or_404().model_copy(deep=True)
    command(client, 'features/seek', {'position': 0})
    assert state.get_or_404().deformations == initial.deformations
    command(client, 'features/seek', {'position': 1})
    assert state.get_or_404().deformations == routed.deformations
    command(client, 'features/seek', {'position': -1})
    verify(state.get_or_404())


def test_separate_history_publication(tmp_path):
    from scripts.agent_structure_guard import publish, audit
    state.load_design(create_empty_part('Separate route publication', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=25), 201)
    for path in ['auto-scaffold-seamed', 'full-autostaple', 'route-for-polymerization', 'loop-skip/apply-deformations']:
        command(client, path, {'revolute_only': True} if path == 'route-for-polymerization' else {})
    command(client, 'assign-scaffold-sequence', {})
    command(client, 'assign-staple-sequences', {})
    design, revision = state.copy_for_persist()
    command(client, 'features/0/edit', dict(params={'radius_nm': 20}, expected_design_id=design.id,
        expected_revision=revision, expected_feature_id=design.feature_log[0].id))
    path = tmp_path / 'separate-revolute.nadoc'
    try:
        publish(state.get_or_404(), path)
        audit(Design.model_validate_json(path.read_text()))
    finally:
        path.unlink(missing_ok=True)


def test_radius_preview_is_read_only_and_confirmation_is_revision_guarded():
    state.load_design(create_empty_part('Revolute confirmation', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    before = state.get_or_404().model_dump_json()
    preview = command(client, 'auto-scaffold-preview')
    assert state.get_or_404().model_dump_json() == before
    assert preview['revolute_adjustments']
    routed = command(client, 'auto-scaffold-seamed', preview['confirmation'])
    assert routed['revolute_adjustments'] == preview['revolute_adjustments']
    after = state.get_or_404().model_dump_json()
    command(client, 'auto-scaffold-seamed', preview['confirmation'], 409)
    assert state.get_or_404().model_dump_json() == after
    command(client, 'full-autostaple', {})
    command(client, 'route-for-polymerization', {'revolute_only': True})
    assert state.get_or_404().feature_log[-1].params['revolute_only'] is True
    assert len([s for s in state.get_or_404().forced_ligations if s.is_periodic_seam]) == 6
    verify(state.get_or_404())


def test_revolute_seam_scope_leaves_partial_arc_ends_unchanged():
    state.load_design(create_empty_part('Scoped seam staples', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    command(client, 'auto-scaffold-seamed')
    command(client, 'revolute', dict(cells=[(r + 10, c) for r, c in CELLS], radius_nm=20, degrees=120), 201)
    partial_ids = set(state.get_or_404().deformations[-1].affected_helix_ids)
    command(client, 'full-autostaple', {})
    def partial_strands():
        return [s for s in state.get_or_404().strands if any(d.helix_id in partial_ids for d in s.domains)]
    before = partial_strands()
    command(client, 'route-for-polymerization', {'revolute_only': True})
    assert partial_strands() == before
    assert all(s.three_prime_helix_id not in partial_ids and s.five_prime_helix_id not in partial_ids
               for s in state.get_or_404().forced_ligations if s.is_periodic_seam)
    verify(state.get_or_404())


@pytest.mark.parametrize('radius,plane', [(25, 'XZ'), (19, 'XY')])
def test_edit_revolute_after_routing_and_sequences(tmp_path, radius, plane):
    state.load_design(create_empty_part('Editable Revolute', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    for path in ['auto-scaffold-seamed', 'full-autostaple', 'route-for-polymerization', 'loop-skip/apply-deformations', 'assign-scaffold-sequence', 'assign-staple-sequences']:
        command(client, path, {'revolute_only': True} if path == 'route-for-polymerization' else {})
    before = state.get_or_404().model_copy(deep=True)
    _, revision = state.copy_for_persist()
    body = dict(params={**before.feature_log[0].params, 'radius_nm': radius, 'plane': plane}, expected_design_id=before.id, expected_revision=revision, expected_feature_id=before.feature_log[0].id)
    if radius == 19:
        body['params']['cells'] = [(r + 2, c) for r, c in CELLS]
    command(client, 'features/0/edit', body)
    after = state.get_or_404().model_copy(deep=True)
    assert after.feature_log[0].params['radius_nm'] == radius
    assert after.feature_log[0].params['plane'] == plane
    assert [(e.id, e.op_kind) for e in after.feature_log] == [(e.id, e.op_kind) for e in before.feature_log]
    assert after.deformations != before.deformations
    assert len([f for f in after.forced_ligations if f.is_periodic_seam]) == 6
    from backend.core.sequences import strand_sequence_length
    assert all(s.sequence and len(s.sequence) == strand_sequence_length(after, s) for s in after.strands)
    verify(after)
    # Editing does not waive the independent molecular bond-review gate.
    from scripts.agent_structure_guard import publish
    from scripts.agent_bond_review import BondReviewRequired
    saved = tmp_path / 'edited-revolute-needs-review.nadoc'
    if radius == 25:
        with pytest.raises(BondReviewRequired):
            publish(after, saved)
        assert not saved.exists()
    frozen = state.get_or_404().model_dump_json()
    command(client, 'features/0/edit', body, 409)  # original revision is stale
    assert state.get_or_404().model_dump_json() == frozen
    command(client, 'undo')
    assert state.get_or_404().deformations == before.deformations
    command(client, 'redo')
    assert state.get_or_404().deformations == after.deformations
    _, revision = state.copy_for_persist()
    body.update(expected_revision=revision, params={'degrees': 180})
    frozen = state.get_or_404().model_dump_json()
    result = client.post('/api/design/features/0/edit', json=body)
    assert result.status_code == 409, result.text
    assert state.get_or_404().model_dump_json() == frozen


def test_edit_partial_revolute_degrees_after_sequencing():
    state.load_design(create_empty_part('Editable arc', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20, degrees=180), 201)
    for path in ['auto-scaffold-seamed', 'full-autostaple', 'assign-scaffold-sequence', 'assign-staple-sequences']:
        command(client, path, {})
    before = state.get_or_404().model_copy(deep=True)
    _, revision = state.copy_for_persist()
    body = dict(params={'degrees': 120}, expected_design_id=before.id, expected_revision=revision, expected_feature_id=before.feature_log[0].id)
    command(client, 'features/0/edit', body)
    after = state.get_or_404()
    assert after.feature_log[0].params['degrees'] == 120
    assert len(after.feature_log) == len(before.feature_log)
    verify(after)
    _, revision = state.copy_for_persist()
    body.update(expected_revision=revision, params={'radius_nm': 1})
    command(client, 'features/0/edit', body, 422)
    assert state.get_or_404() is after
    body.update(expected_revision=revision, params={'history_seed': 'another-seed'})
    command(client, 'features/0/edit', body, 422)
    assert state.get_or_404() is after


def test_revolute_edit_preview_uses_prefix_without_changing_routed_design():
    state.load_design(create_empty_part('Live edit preview', 'HONEYCOMB'))
    client = TestClient(app)
    command(client, 'revolute', dict(cells=CELLS, radius_nm=20), 201)
    command(client, 'auto-scaffold-seamed')
    command(client, 'full-autostaple', {})
    source, revision = state.copy_for_persist()
    frozen = state.get_or_404().model_dump_json()
    body = dict(params={}, expected_design_id=source.id, expected_revision=revision,
                expected_feature_id=source.feature_log[0].id, include_prefix=True)
    original = command(client, 'features/0/revolute-preview', body)
    assert original['prefix']['helices'] == []  # The footprint is vacant for re-selection.
    assert len(original['helix_paths_nm']) == len(CELLS)
    body['params'] = {'radius_nm': 19, 'cells': CELLS[:2]}
    revised = command(client, 'features/0/revolute-preview', body)
    assert len(revised['helix_paths_nm']) == 2
    assert revised['helix_paths_nm'] != original['helix_paths_nm']
    assert state.get_or_404().model_dump_json() == frozen
    body['expected_revision'] -= 1
    command(client, 'features/0/revolute-preview', body, 409)
    assert state.get_or_404().model_dump_json() == frozen
