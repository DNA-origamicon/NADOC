"""Stale recovery may join a saved descendant; unsaved alternatives survive."""
from backend.api.part_session_recovery import reconcile
from backend.core.models import Design
from backend.core.document_operations import initialize, record
from backend.core.project_revisions import refresh_active_revision


def edit(design, title):
    updated = design.model_copy(update={'metadata': design.metadata.model_copy(update={'name': title})})
    return record(design, updated, 'document-metadata',
                  {'before': {'name': design.metadata.name}, 'changes': {'name': title}})


def test_saved_ancestors_resolve_to_one_head_independent_of_iteration_order(tmp_path):
    first = refresh_active_revision(tmp_path, initialize(Design(), identity='main', name='Main'))
    latest = refresh_active_revision(tmp_path, edit(first, 'Latest'))
    for candidates in ({'old': first, 'new': latest}, {'new': latest, 'old': first}):
        recovered, conflicts = reconcile(candidates, tmp_path)
        assert not conflicts
        assert recovered['old'] is recovered['new']
        assert recovered['old'] == latest


def test_unsaved_edit_is_not_replaced_with_older_saved_state(tmp_path):
    first = refresh_active_revision(tmp_path, initialize(Design(), identity='main', name='Main'))
    unsaved = edit(first, 'Unsaved')
    recovered, conflicts = reconcile({'old': first, 'working': unsaved}, tmp_path)
    assert not conflicts
    assert recovered['old'] == unsaved


def test_conflicting_unsaved_alternatives_are_not_admitted_as_two_editors(tmp_path):
    first = refresh_active_revision(tmp_path, initialize(Design(), identity='main', name='Main'))
    a, b = edit(first, 'A'), edit(first, 'B')
    recovered, conflicts = reconcile({'one': a, 'two': b}, tmp_path)
    assert not recovered
    assert set(conflicts) == {'one', 'two'}
    assert a.metadata.name == 'A' and b.metadata.name == 'B'
