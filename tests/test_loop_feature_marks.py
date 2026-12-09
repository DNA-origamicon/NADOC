"""Historical output inspection never edits the active design or assumes live marks."""
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from backend.api.part_loop_feature_marks import feature_marks


def state(*marks):
    return NS(helices=[NS(id='h', loop_skips=[NS(bp_index=bp, delta=delta) for bp, delta in marks])])


def source():
    return NS(recipe_root=object(), feature_log=[NS(op_kind='apply-loop-skips', suppressed=False)])


def test_exact_additions_and_changed_counts_exclude_unchanged_and_removed_marks():
    design = source()
    seek = Mock(side_effect=[state((4, -1), (8, 1), (12, -1)), state((4, -1), (8, 2), (16, -1))])
    assert feature_marks(design, 0, seek) == [
        dict(kind='feature-loop-skip', helixId='h', bpIndex=8, delta=2),
        dict(kind='feature-loop-skip', helixId='h', bpIndex=16, delta=-1),
    ]
    assert [call.args[1] for call in seek.call_args_list] == [-2, 0]
    assert all(call.args[0] is design for call in seek.call_args_list)


def test_older_entry_uses_its_own_prefix_not_latest_marks():
    design = source()
    design.feature_log = [NS(op_kind='other'), design.feature_log[0], NS(op_kind='other')]
    seek = Mock(side_effect=[state(), state((8, 1))])
    assert feature_marks(design, 1, seek)[0]['bpIndex'] == 8
    assert [call.args[1] for call in seek.call_args_list] == [0, 1]


def test_suppressed_entry_has_no_output():
    design = source()
    design.feature_log[0].suppressed = True
    seek = Mock()
    assert feature_marks(design, 0, seek) == []
    seek.assert_not_called()


@pytest.mark.parametrize('index', [-1, 1])
def test_missing_entry(index):
    with pytest.raises(HTTPException) as exc:
        feature_marks(source(), index, Mock())
    assert exc.value.status_code == 404


def test_unrecoverable_legacy_does_not_guess_from_current_geometry():
    design = source()
    design.recipe_root = None
    design.feature_log[0].evicted = True
    with pytest.raises(HTTPException) as exc:
        feature_marks(design, 0, Mock())
    assert exc.value.status_code == 409


def test_read_only_route_returns_document_revision_and_feature_identity(monkeypatch):
    from backend.api import crud, routes_loop_skip
    design = source()
    design.id = 'd'
    design.feature_log[0].id = 'f'
    monkeypatch.setattr(routes_loop_skip.design_state, 'copy_for_persist', lambda: (design, 17))
    monkeypatch.setattr(crud, '_seek_feature_log', Mock(side_effect=[state(), state((8, -1))]))
    mutate = Mock(side_effect=AssertionError('Inspection must not mutate'))
    monkeypatch.setattr(routes_loop_skip.design_state, 'mutate_with_feature_log', mutate)
    assert routes_loop_skip.loop_skip_feature_marks(0) == {
        'design_id': 'd', 'revision': 17, 'feature_id': 'f',
        'marks': [dict(kind='feature-loop-skip', helixId='h', bpIndex=8, delta=-1)],
    }
    mutate.assert_not_called()
