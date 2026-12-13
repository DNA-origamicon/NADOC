import hashlib

import pytest

from backend.api import pinned_np_engine as engine
from backend.core.part_command_errors import CommandContractError
from backend.core.part_history_contract import FIELD_ROLES
from backend.core.part_history_proof import authoring_value
from tests.plasmonic_input import read_plasmonic_input
from tests.test_attachment_geometry_dependencies import attachment  # noqa: F401

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def _read_saved_part():
    path = engine.ROOT / 'workspace/Plasmonic_strain_gauge.nadoc'
    # The user added five native commands since the original 14-row fixture.
    # Accept only this explicitly reviewed revision or the original exact input;
    # unknown changes still fail the shared source guard.
    if path.exists():
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() == '2e821a5ee4da0581b9d2089ae9eb67a59b0e4d270ef521456a06788716d4dc5b':
            return raw
    return read_plasmonic_input(path)


@pytest.fixture(scope='module')
def saved_attachment():
    """Historical command and source, reconstructed from its actual native rows.

    A fresh attachment fixture uses today's engine and cannot be an oracle for
    an archived implementation after numerical changes. No saved diff/snapshot
    is executed, and neither original fitting command is repinned.
    """
    from backend.api.part_proof_commands import execute_long
    from backend.core.models import Design
    from backend.core.part_history_proof import command_rows, root_design

    raw = _read_saved_part()
    saved = Design.model_validate_json(raw)
    if len(saved.feature_log) > 14:
        from backend.api.part_recipe_edit import regenerate
        saved = regenerate(saved, saved.feature_log[:14], lambda: None, executor=execute_long,
                           use_cache=False, preserve_document=False)
    command = saved.feature_log[-1]
    assert command.op_kind == 'nanoparticle-attach-overhang'
    assert command.params['engine']['implementation_sha256'] == engine.IMPLEMENTATION
    prefix = saved.copy_with(feature_log=saved.feature_log[:-1])
    before = root_design(saved.recipe_root, input_sources=saved.input_sources)
    for _, kind, params in command_rows(prefix, None):
        before = execute_long(kind, before, params)
    before = before.copy_with(feature_log=prefix.feature_log)
    return before, saved


def assert_same_authoring(actual, expected):
    for name, role in FIELD_ROLES.items():
        if role == 'authoring':
            assert authoring_value(actual, name) == authoring_value(expected, name), name


def test_archive_inventory_is_exact_and_unknown_pins_fail():
    files = engine.archive_files(engine.IMPLEMENTATION)
    assert len(files) == 63
    assert 'backend/core/part_np_fitting_contract.py' in files
    with pytest.raises(CommandContractError, match='not installed'):
        engine.archive_files('0' * 64)


def test_pre_constraint_move_engine_is_archived_without_rewriting_its_kernel():
    files = engine.archive_files('c0fbbd9657db607eba37bf531b875f254bebb151392ebd29f8b44e62a14dee73')
    assert len(files) == 73
    assert b'check_motion_constraints' not in files['backend/core/nanoparticle_tether_move.py']
    assert b"def move_tethered_nanoparticle" in files['backend/core/nanoparticle_tether_move.py']


def test_archive_bytes_are_authenticated_before_materialization(tmp_path, monkeypatch):
    root = tmp_path / 'backend/engine_archives'; root.mkdir(parents=True)
    name = engine.ARCHIVES[engine.IMPLEMENTATION][0]
    (root / name).write_bytes(b'not a trusted engine')
    monkeypatch.setattr(engine, 'ROOT', tmp_path)
    with pytest.raises(CommandContractError) as error:
        engine.archive_files(engine.IMPLEMENTATION)
    assert error.value.code == 'engine_mismatch'


def test_pre_algebraic_start_archive_retains_manual_constraint_checks():
    files = engine.archive_files('405c79c38da4dfbaad9dbaa8338a3529c827e32b4672e1393ce5dd8a5ec9df2f')
    assert len(files) == 74
    assert b'check_motion_constraints' in files['backend/core/nanoparticle_tether_move.py']
    assert 'backend/core/nanoparticle_algebraic_start.py' not in files


def test_pre_optimization_archive_retains_original_ranked_start_order():
    files = engine.archive_files('61fa92c103eea60c77ebb3c99affa53f48619f8a169945c5adf4394cedfb3f90')
    assert len(files) == 75
    assert 'backend/core/nanoparticle_algebraic_start.py' in files
    assert b'capsule-cheap-first-v1' not in files['backend/core/nanoparticle_distal_placement.py']
    assert b'native_records' not in files['backend/core/nanoparticle_attachment_preparation.py']


def test_pre_expanded_search_engine_retains_exact_bounded_placement():
    files = engine.archive_files('a4fe0a0b11952d863d16e2758b0b7bb2bf15e511152be29d52004703cec8d301')
    assert len(files) == 75
    assert b'extended-two-tether' not in files['backend/core/nanoparticle_distal_placement.py']
    assert b'max_nfev=min(iterations, 12)' in files['backend/core/nanoparticle_feasible_solver.py']


def test_checkpoint_search_engine_keeps_its_original_profile_semantics():
    files = engine.archive_files('2c925a029148a9755b1d1686e5dd5dbd72b16128e53fd4dbbd2cfdc8da877212')
    assert len(files) == 75
    assert b'extended-two-tether' in files['backend/core/nanoparticle_distal_placement.py']
    assert b'search_mode' not in files['backend/api/part_np_fitting_commands.py']


def test_isolated_archived_command_matches_native_recorded_result(saved_attachment):
    before, after = saved_attachment
    command = after.feature_log[-1]
    restored = engine.execute(engine.IMPLEMENTATION, command.op_kind, before, command.params)
    assert_same_authoring(restored, after)
    assert restored.id == before.id
    assert restored.feature_log == before.feature_log  # caller records the operation


def test_current_engine_is_not_dispatched_and_unknown_kinds_never_execute(attachment, monkeypatch):  # noqa: F811
    before, after = attachment
    command = after.feature_log[-1]
    monkeypatch.setattr(engine, 'execute', lambda *_a, **_k: pytest.fail('unexpected archived execution'))
    assert engine.dispatch(command.op_kind, before, command.params) is None
    assert engine.dispatch('unknown-kind', before, command.params) is None


def test_changed_current_manifest_dispatches_the_authored_engine(saved_attachment, monkeypatch):
    from backend.core import part_np_fitting_contract as contract
    before, after = saved_attachment
    command = after.feature_log[-1]
    monkeypatch.setattr(contract, 'implementation_manifest', lambda: {'changed': True})
    restored = engine.dispatch(command.op_kind, before, command.params)
    assert_same_authoring(restored, after)


def test_archived_runtime_pin_is_not_waived(saved_attachment):
    before, after = saved_attachment
    command = after.feature_log[-1]
    params = {**command.params, 'engine': {**command.params['engine'], 'runtime_sha256': '0' * 64}}
    with pytest.raises(CommandContractError) as error:
        engine.execute(engine.IMPLEMENTATION, command.op_kind, before, params)
    assert error.value.code == 'runtime_mismatch'


def test_timeout_reaps_child_and_removes_owned_source_tree(saved_attachment, tmp_path, monkeypatch):
    before, after = saved_attachment
    command = after.feature_log[-1]
    monkeypatch.setattr(engine.tempfile, 'tempdir', str(tmp_path))
    with pytest.raises(CommandContractError) as error:
        engine.execute(engine.IMPLEMENTATION, command.op_kind, before, command.params, timeout=.001)
    assert error.value.code == 'engine_timeout'
    assert not list(tmp_path.glob('nadoc-pinned-engine-*'))


@pytest.mark.parametrize('kind', sorted(engine.APPLICATION_KINDS))
def test_application_dispatch_uses_placement_engine(kind, saved_attachment, monkeypatch):
    from backend.core import part_np_fitting_contract as contract

    before, saved = saved_attachment
    pin = saved.feature_log[-1].params['engine']
    params = {'nanoparticle_application_version': 3, 'placement_engine': pin}
    calls = []
    result = object()
    monkeypatch.setattr(contract, 'implementation_manifest', lambda: {'changed': True})
    monkeypatch.setattr(engine, 'execute', lambda *args: calls.append(args) or result)
    assert engine.dispatch(kind, before, params) is result
    assert calls == [(engine.IMPLEMENTATION, kind, before, params)]


@pytest.mark.parametrize('kind,params', [
    ('nanoparticle-connection-version-create', {'placement_engine': {}}),
    ('nanoparticle-connection-version-patch', {'nanoparticle_application_version': 3}),
    ('nanoparticle-connection-version-delete', {'nanoparticle_application_version': 3, 'placement_engine': {}}),
    ('nanoparticle-patch', {'engine': {}}),
    ('nanoparticle-patch', {'np_fitting_version': 1, 'engine': None}),
])
def test_non_numerical_or_missing_pin_stays_with_native_contract(kind, params, monkeypatch):
    monkeypatch.setattr(engine, 'execute', lambda *_a, **_k: pytest.fail('unexpected archived execution'))
    assert engine.dispatch(kind, object(), params) is None


def test_saved_plasmonic_history_replays_with_archived_fitting_dispatch(monkeypatch):
    from backend.core.models import Design
    from backend.core.part_history_contract import assess_part_history
    from backend.core import part_np_fitting_contract as contract
    from backend.api.part_proof_commands import execute_long, dependencies
    design = Design.model_validate_json(_read_saved_part())
    monkeypatch.setattr(contract, 'implementation_manifest', lambda: {'different_current_engine': True})
    proof = assess_part_history(design, execute=execute_long, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    assert proof['checked_commands'] == len(design.feature_log)
