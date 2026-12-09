"""No authoring path may accept deletion marks on empty DNA sites."""
import pytest
from fastapi import HTTPException
from backend.core.lattice import make_bundle_design
from backend.core.models import Direction, Domain, LoopSkip, Strand, StrandType
from backend.core.skip_occupancy import empty_skip_sites, require_occupied_skips
from backend.core.loop_skip_calculator import apply_loop_skips
from backend.core.validator import validate_design
from backend.core.occupancy import require_unique_occupancy
from backend.core.part_structure_gate import require_valid_structure
from backend.api import state
from backend.api.part_native_commands import build_loop
from backend.api.part_routing_recording import record_loop_skip
from backend.api.headless_build import scratch_session


def source(*, kind=StrandType.SCAFFOLD, direction=Direction.FORWARD, reference=False):
    design = make_bundle_design([(0, 0)], length_bp=24)
    hid = design.helices[0].id
    ends = (4, 12) if direction == Direction.FORWARD else (12, 4)
    strand = Strand(id='owner', strand_type=kind, is_reference=reference,
                    domains=[Domain(helix_id=hid, start_bp=ends[0], end_bp=ends[1], direction=direction)])
    return design.copy_with(strands=[strand]), hid


def marked(design, bp):
    return design.copy_with(helices=[design.helices[0].model_copy(
        update={'loop_skips': [LoopSkip(bp_index=bp, delta=-1)]})])


@pytest.mark.parametrize('kind', [StrandType.SCAFFOLD, StrandType.STAPLE])
@pytest.mark.parametrize('direction', [Direction.FORWARD, Direction.REVERSE])
@pytest.mark.parametrize('bp', [4, 8, 12])
def test_single_track_and_inclusive_endpoints_are_valid(kind, direction, bp):
    design, hid = source(kind=kind, direction=direction)
    result = apply_loop_skips(design, {hid: [LoopSkip(bp_index=bp, delta=-1)]})
    assert not empty_skip_sites(result)
    require_occupied_skips(result)  # Deleted nucleotides still have domain ownership.


@pytest.mark.parametrize('bp', [0, 3, 13, 23])
def test_manual_and_generated_application_reject_empty_sites(bp):
    design, hid = source()
    before = design.model_dump_json()
    with pytest.raises(ValueError, match='Skip on empty location'):
        apply_loop_skips(design, {hid: [LoopSkip(bp_index=bp, delta=-1)]})
    with pytest.raises(ValueError, match='Skip on empty location'):
        build_loop('loop-skip-insert', design, {'helix_id': hid, 'bp_index': bp, 'delta': -1})
    assert design.model_dump_json() == before


def test_reference_dna_still_covers_its_displayed_skip_sites():
    design, hid = source(reference=True)
    assert empty_skip_sites(marked(design, 8)) == []
    assert empty_skip_sites(marked(design, 20)) == [{'helix_id': hid, 'bp_index': 20}]


def test_gap_between_domains_is_not_coverage():
    design, hid = source()
    strand = design.strands[0].model_copy(update={'domains': [
        Domain(helix_id=hid, start_bp=4, end_bp=6, direction=Direction.FORWARD),
        Domain(helix_id=hid, start_bp=10, end_bp=12, direction=Direction.FORWARD)]})
    assert empty_skip_sites(marked(design.copy_with(strands=[strand]), 8))


def test_no_validator_replay_or_publication_gate_can_pass_orphan_skip():
    from scripts.agent_structure_guard import audit, _audit
    design, _ = source()
    invalid = marked(design, 20)
    report = validate_design(invalid)
    assert not report.passed
    assert any(not row.ok and 'empty locations' in row.message for row in report.results)
    for gate in (require_unique_occupancy, require_valid_structure, audit, _audit):
        with pytest.raises(ValueError, match='Skip on empty location'):
            gate(invalid)


def test_recorded_invalid_insert_rolls_back_everything():
    design, hid = source()
    with scratch_session():
        state.load_design(design)
        before = state.get_or_404().model_dump_json()
        revision = state.revision()
        with pytest.raises(HTTPException) as error:
            record_loop_skip('loop-skip-insert', {'helix_id': hid, 'bp_index': 20, 'delta': -1})
        assert error.value.status_code == 422
        assert state.get_or_404().model_dump_json() == before
        assert state.revision() == revision


def test_deleting_last_owner_cannot_publish_an_orphan():
    design, _ = source()
    valid = marked(design, 8)
    with scratch_session():
        state.load_design(valid)
        with pytest.raises(HTTPException) as error:
            state.set_design(valid.copy_with(strands=[]))
        assert error.value.detail['code'] == 'skip_on_empty_location'
        assert state.get_or_404().strands


def test_legacy_orphan_can_be_read_and_explicitly_removed():
    design, hid = source()
    with scratch_session():
        state.load_design(marked(design, 20))
        updated, _, _ = record_loop_skip('loop-skip-insert', {'helix_id': hid, 'bp_index': 20, 'delta': 0})
        assert empty_skip_sites(updated) == []
        assert updated.feature_log  # Removal is recorded, not a hidden cleanup.


def test_linker_does_not_count_as_scaffold_or_staple_coverage():
    design, _ = source(kind=StrandType.LINKER)
    assert empty_skip_sites(marked(design, 8))


def test_generic_native_replay_wrapper_refuses_bad_process_output(monkeypatch):
    from backend.api import part_proof_commands
    design, _ = source()
    monkeypatch.setattr(part_proof_commands, '_execute_candidate', lambda *args, **kwargs: marked(design, 20))
    with pytest.raises(ValueError, match='Skip on empty location'):
        part_proof_commands._execute('any-generative-command', design, {}, expensive=False)


def test_http_rejects_blank_site_and_preserves_the_document():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api.routes_loop_skip import router
    app = FastAPI()
    app.include_router(router)
    design, hid = source()
    with scratch_session():
        state.load_design(design)
        before = state.get_or_404().model_dump_json()
        with TestClient(app) as client:
            response = client.post('/design/loop-skip/insert', json={
                'helix_id': hid, 'bp_index': 20, 'delta': -1})
        assert response.status_code == 422
        assert 'Skip on empty location' in response.json()['detail']
        assert state.get_or_404().model_dump_json() == before
