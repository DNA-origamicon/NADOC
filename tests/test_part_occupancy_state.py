from uuid import uuid4
import pytest

from backend.api import doc_context, state
from backend.core.models import Design
from backend.core.incremental_occupancy import OccupancyIndex
from tests.test_incremental_occupancy import strand, canonical
from types import SimpleNamespace as NS
from tests.test_attachment_geometry_dependencies import attachment as attachment_fixture

attachment = attachment_fixture

pytestmark = pytest.mark.headless


def test_complete_projection_scopes_sweeps_and_includes_deletion(monkeypatch):
    from backend.core import incremental_occupancy as module
    values = [strand(str(i), (str(i), 0, 10, 'FORWARD')) for i in range(1000)]
    index = OccupancyIndex(values)
    original = module._sweep
    visited = []
    def sweep(lane, claims):
        visited.append(lane)
        return original(lane, claims)
    monkeypatch.setattr(module, '_sweep', sweep)
    values[0] = strand('0', ('1', 0, 10, 'FORWARD'))
    patch = index.prepare_complete(values[:-1], expected_revision=0)
    assert set(visited) == {('0', 'FORWARD'), ('1', 'FORWARD'), ('999', 'FORWARD')}
    from backend.core.occupancy import _occupancy_conflicts
    assert canonical(index.preview_conflicts(patch)) == canonical(_occupancy_conflicts(NS(strands=values[:-1])))
    assert index.conflicts() == ([], 0)


@pytest.fixture
def session():
    doc = '__occupancy_state_' + str(uuid4())
    token = doc_context.set_current_doc(doc)
    state.load_design(Design(id=str(uuid4())))
    current = state._session()
    try:
        yield current
    finally:
        with state._lock:
            state._sessions.pop(doc, None)
        doc_context.reset_current_doc(token)


def test_native_replacements_reuse_index_and_unknown_edits_retire_it(session, monkeypatch):
    state.set_design(session.design.model_copy(deep=True))
    first = session.occupancy_evidence
    assert first is not None and first.source is session.design
    def full_sweep_forbidden(*args, **kwargs):
        pytest.fail('unchanged replacement must not resweep native occupancy')
    from backend.core import occupancy
    monkeypatch.setattr(occupancy, 'occupancy_conflicts', full_sweep_forbidden)
    state.set_design(session.design.model_copy(deep=True))
    assert session.occupancy_evidence.index is first.index
    assert session.occupancy_evidence.revision == session.revision
    with state._lock:
        state._bump_revision(session)
    assert session.occupancy_evidence is None


def test_failed_publication_never_adopts_candidate_index(session, monkeypatch):
    state.set_design(session.design.model_copy(deep=True))
    before, revision = session.design, session.revision
    bump = state._bump_revision
    def fail(s):
        bump(s)
        raise RuntimeError('after bump')
    monkeypatch.setattr(state, '_bump_revision', fail)
    with pytest.raises(RuntimeError, match='after bump'):
        state.set_design(session.design.model_copy(deep=True))
    assert session.design is before and session.revision == revision
    assert session.occupancy_evidence is None


def test_undo_redo_retires_candidate_evidence(session):
    state.set_design(session.design.model_copy(deep=True))
    assert session.occupancy_evidence is not None
    state.undo()
    assert session.occupancy_evidence is None
    state.redo()
    assert session.occupancy_evidence is None


def test_rejected_projection_preserves_previous_index(session):
    from backend.api.part_occupancy_state import prepare
    from fastapi import HTTPException
    from tests.test_occupancy_uniqueness import _strand
    from backend.core.models import Direction
    # Validation-only projections; no authored structure is saved or delivered.
    candidate = session.design.copy_with(strands=[_strand('a', 'h', 0, 5, Direction.FORWARD)])
    staged = prepare(session, candidate)
    state._assert_occupancy(candidate, occupancy_result=staged.conflicts)
    # Exercise native transaction with an empty valid document separately;
    # install only disposable interval evidence for the scoped conflict check.
    state.set_design(session.design.model_copy(deep=True))
    previous = session.occupancy_evidence
    bad = session.design.copy_with(strands=[_strand('a', 'h', 0, 5, Direction.FORWARD),
                                           _strand('b', 'h', 3, 7, Direction.FORWARD)])
    staged = prepare(session, bad)
    with pytest.raises(HTTPException) as error:
        state._assert_occupancy(bad, occupancy_result=staged.conflicts)
    assert error.value.detail['conflicting_slots'] == 3
    assert session.occupancy_evidence is previous
    assert previous.index.conflicts() == ([], 0)


@pytest.mark.slow
def test_native_recorded_attachment_reuses_index_and_refuses_collision(session, attachment):
    from fastapi import HTTPException
    from backend.core.occupancy import _occupancy_conflicts
    before, after = attachment
    state.load_design(None)
    state.load_design(before)
    current = state._session()
    state.set_design(before.model_copy(deep=True))
    index = current.occupancy_evidence.index
    state.set_design(after.model_copy(deep=True))
    assert current.occupancy_evidence.index is index
    assert index.conflicts() == _occupancy_conflicts(current.design) == ([], 0)
    source, revision = current.design, current.revision
    duplicate = source.strands[0].model_copy(update={'id': 'invalid-test-duplicate'})
    invalid = source.copy_with(strands=[*source.strands, duplicate])
    with pytest.raises(HTTPException) as error:
        state.set_design(invalid)
    assert error.value.detail['code'] == 'nucleotide_double_occupancy'
    assert current.design is source and current.revision == revision
    assert current.occupancy_evidence.index is index and index.conflicts() == ([], 0)
