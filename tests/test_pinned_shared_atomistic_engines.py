"""Exact source preservation for other contracts sharing sparse atomistic code."""
import hashlib

import pytest

from backend.api import pinned_np_engine as engine

pytestmark = pytest.mark.headless

PINS = [
    ('29d3d5f44e7edf9cf70d7fb01d74aad2eda00917ef7a51b32e5f3f7b6b171ae6', 39,
     'duplex-relax', 'relaxation_version', 'nadoc.duplex-relax-native.v1'),
    ('210f2ec36e31bd5fd6fb762f29b6df4a15dd5f585f59b040f00999b8c8157f4d', 49,
     'nanoparticle-biotin-dna', 'biotin_version', 'nadoc.biotin-dna-native.v1'),
    ('a4b440bc091cd31b1fc3601b4c39bbcaa0d0ceaecba939d35cb2b0b617cfeb78', 36,
     'photoproduct-create', 'conversion_version', 'nadoc.cpd-native-engine.v1'),
]


@pytest.mark.parametrize('identity,count,kind,version,engine_id', PINS)
def test_related_archive_preserves_all_source_and_data(identity, count, kind, version, engine_id):
    from backend.core.part_numerical_runtime import digest
    files = engine.archive_files(identity)
    assert len(files) == count
    manifest = engine.installed_manifest(engine_id)
    for group in ('files', 'data'):
        for name in manifest.get(group, {}):
            manifest[group][name] = hashlib.sha256(files[name]).hexdigest()
    assert digest(manifest) == identity
    old_np = engine.archive_files('61fa92c103eea60c77ebb3c99affa53f48619f8a169945c5adf4394cedfb3f90')
    assert files['backend/core/atomistic.py'] == old_np['backend/core/atomistic.py']


@pytest.mark.parametrize('identity,count,kind,version,engine_id', PINS)
def test_only_versioned_registered_related_commands_dispatch(monkeypatch, identity, count, kind, version, engine_id):
    calls = []
    source, result = object(), object()
    monkeypatch.setattr(engine, 'execute', lambda *args: calls.append(args) or result)
    params = {version: 1, 'engine': {'id': engine_id, 'implementation_sha256': identity}}
    assert engine.dispatch(kind, source, params) is result
    assert calls == [(identity, kind, source, params)]
    assert engine.dispatch(kind, source, {'engine': params['engine']}) is None
    assert engine.dispatch('unknown-kind', source, params) is None
    assert len(calls) == 1


def test_archived_duplex_replays_without_repinning():
    from backend.core import part_duplex_relax_contract as contract
    from tests.test_part_duplex_relax_contract import connected, inputs
    from backend.core.part_history_proof import AUTHORING_FIELDS
    # Existing bounded contract fixture; no new authored structure or file.
    source = connected()
    params = contract.prepare_command(source, inputs())
    identity = PINS[0][0]
    params['engine']['implementation_sha256'] = identity
    before = source.model_dump_json()
    first = engine.dispatch('duplex-relax', source, params)
    second = engine.dispatch('duplex-relax', source, params)
    assert first.model_dump(include=AUTHORING_FIELDS) == second.model_dump(include=AUTHORING_FIELDS)
    assert source.model_dump_json() == before
    assert params['engine']['implementation_sha256'] == identity
