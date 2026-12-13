"""Lossless worker input, revision ownership and isolated allocation cleanup."""
from collections import OrderedDict
import gc
import pickle
from types import SimpleNamespace

import pytest

from backend.api import attachment_display_capture as cache
from backend.api.attachment_geometry_transfer import pack, unpack
from backend.api import attachment_worker_gc as worker_gc

pytestmark = pytest.mark.headless


@pytest.mark.parametrize('records', [[], [{}, {}], [
    {'bp_index': 4, 'backbone_position': [0.12345678901234567, 2., 3.],
     'helical_site': {'axis_point': [1., 2., 3.], 'phase_roll_rad': .231}, 'future_field': {'a': [1, None]}},
    {'base_normal': [0., 1., 0.], 'bp_index': 8, 'overhang_id': None},
    {'bp_index': 9, 'backbone_position': [9., 8., 7.],
     'helical_site': {'axis_point': [4., 5., 6.], 'phase_roll_rad': .9}, 'future_field': {'a': [2]}},
]])
def test_private_columns_preserve_every_field_precision_and_row_order(records):
    actual = unpack(pickle.loads(pickle.dumps(pack(records), protocol=pickle.HIGHEST_PROTOCOL)))
    assert actual == records
    assert [tuple(row) for row in actual] == [tuple(row) for row in records]
    if records:
        assert actual[0] is not records[0]


@pytest.mark.parametrize('packet', [
    ('columns', 2, {'bp_index': ('list', [1])}),
    ('groups', 2, [([0], ('columns', 1, {}))]),
    ('groups', 1, [([0, 0], ('columns', 2, {}))]),
    ('unknown', 0, {}),
])
def test_partial_or_ambiguous_private_records_are_rejected(packet):
    with pytest.raises(ValueError):
        unpack(packet)


def test_numpy_buffers_respect_byte_limit_and_optional_geometry_can_be_dropped():
    from backend.api.part_attachment_worker_preparation import encode_source
    from backend.api.part_verification_worker import WorkerLimit
    source = {'private_source': 'unchanged'}  # Codec-only input, no molecular fixture.
    records = [{'backbone_position': [float(i), .1, .2]} for i in range(100)]
    full = encode_source(source, native_records=records, limit=100_000)
    packet = pickle.loads(full)
    assert packet['source'] == source
    assert unpack(packet['geometry']) == records
    bare = encode_source(source, limit=100_000)
    assert encode_source(source, native_records=records, limit=len(bare)) == bare
    with pytest.raises(WorkerLimit):
        encode_source(source, native_records=records, limit=len(bare) - 1)


class DisplaySource:
    nanoparticles = [object()]


@pytest.fixture
def display_owner(monkeypatch):
    source = DisplaySource()
    session = SimpleNamespace(design=source, revision=7, identity='session')
    monkeypatch.setattr(cache.state, '_session', lambda: session)
    monkeypatch.setattr(cache, 'get_current_doc', lambda: 'doc')
    monkeypatch.setattr(cache, '_entries', OrderedDict())
    return source, session, ('doc', 'session', 7, 'particle')


def test_display_capture_cannot_cross_source_revision_session_or_document(display_owner):
    source, session, key = display_owner
    records = [{'backbone_position': [1., 2., 3.]}]
    for wrong in [('other', *key[1:]), (key[0], 'other', *key[2:]),
                  (*key[:2], 8, key[3])]:
        cache.remember(source, records, key[:3])
        assert cache.for_preparation(source, wrong) is None
    cache.remember(source, records, key[:3])
    assert cache.for_preparation(source, key) is records
    assert cache.for_preparation(source, key) is None
    cache.remember(source, records, key[:3])
    assert cache.for_preparation(DisplaySource(), key) is None
    cache.remember(source, records, key[:3])
    session.revision += 1
    assert cache.for_preparation(source, key) is None
    cache.remember(source, records, key[:3])  # An emission finishing after an edit.
    assert not cache._entries


def test_display_capture_has_no_precomputation_and_eviction_is_a_cache_miss(display_owner, monkeypatch):
    from backend.core import design_geometry
    source, session, key = display_owner
    records, calls = [{'bp_index': 3}], []
    def native(current, **options):
        calls.append((current, options))
        return records
    monkeypatch.setattr(design_geometry, '_geometry_for_helices', native)
    assert cache.native_display_geometry(source) is records
    assert calls == [(source, {})]
    assert cache.for_preparation(source, key) is records
    monkeypatch.setattr(cache, 'MAX_RECORDS', 0)
    assert cache.native_display_geometry(source) is records
    assert cache.for_preparation(source, key) is None
    assert len(calls) == 2


def test_display_releases_previous_capture_before_allocating_replacement(display_owner, monkeypatch):
    from backend.core import design_geometry
    source, _, key = display_owner
    cache.remember(source, [{'bp_index': 1}], key[:3])
    def native(*_args, **_options):
        assert not cache._entries
        return [{'bp_index': 2}]
    monkeypatch.setattr(design_geometry, '_geometry_for_helices', native)
    cache.native_display_geometry(source)
    assert cache.for_preparation(source, key) == [{'bp_index': 2}]


def test_noncanonical_and_partial_display_does_not_feed_attachment(display_owner, monkeypatch):
    from backend.core import design_geometry
    source, _, key = display_owner
    monkeypatch.setattr(design_geometry, '_geometry_for_design', lambda *_a, **_k: [])
    monkeypatch.setattr(design_geometry, '_geometry_for_helices', lambda *_a, **_k: [])
    cache.native_display_geometry(source, measured_positioning=False)
    cache.native_display_geometry(source, helix_ids=frozenset({'one'}))
    assert cache.for_preparation(source, key) is None


@pytest.mark.parametrize('enabled_before', [True, False])
def test_worker_collects_once_before_completion_and_restores_gc_after_failure(monkeypatch, enabled_before):
    monkeypatch.setattr(worker_gc.multiprocessing, 'current_process',
                        lambda: SimpleNamespace(name='nadoc-attachment-worker'))
    observed = []
    monkeypatch.setattr(worker_gc.gc, 'collect', lambda: observed.append('cleanup'))
    original = gc.isenabled()
    try:
        (gc.enable if enabled_before else gc.disable)()
        with pytest.raises(RuntimeError, match='failure'):
            with worker_gc.allocation_scope():
                assert not gc.isenabled()
                with worker_gc.allocation_scope():
                    assert not gc.isenabled()
                    raise RuntimeError('failure')
        observed.append('completed')
        assert observed == ['cleanup', 'completed']
        assert gc.isenabled() is enabled_before
    finally:
        (gc.enable if original else gc.disable)()


def test_server_and_other_workers_never_change_gc(monkeypatch):
    monkeypatch.setattr(worker_gc.multiprocessing, 'current_process',
                        lambda: SimpleNamespace(name='MainProcess'))
    monkeypatch.setattr(worker_gc.gc, 'disable', lambda: pytest.fail('Server GC changed'))
    monkeypatch.setattr(worker_gc.gc, 'collect', lambda: pytest.fail('Server GC collected'))
    with worker_gc.allocation_scope():
        pass


@pytest.mark.slow
def test_native_records_round_trip_and_reuse_keeps_authoritative_geometry(monkeypatch):
    from experiments.nanoparticle_multi_distal_review import source
    from backend.core.design_geometry import fitting_geometry
    from backend.core import nanoparticle_attachment_preparation as preparation
    design, _ = source(2)
    native = fitting_geometry(design)
    received = unpack(pickle.loads(pickle.dumps(pack(native))))
    assert received == native
    monkeypatch.setattr(preparation, 'fitting_geometry', lambda *_: pytest.fail('Duplicate source emission'))
    prepared = preparation.prepare_attachment(design, 'gold', native_records=received)
    assert prepared.geometry_reused
    assert prepared.records is received
    with preparation.use_attachment_preparation(prepared, design, 'gold'):
        assert preparation.prepared_geometry(design, 'gold')[1] == native
    assert preparation.prepared_geometry(design, 'gold') is None


@pytest.mark.slow
def test_corrupt_optional_geometry_transfer_falls_back_to_native_source():
    from multiprocessing.shared_memory import SharedMemory
    from backend.api.part_attachment_worker_preparation import read_source
    from experiments.nanoparticle_multi_distal_review import source
    design, _ = source(2)
    raw = pickle.dumps({'format': 'attachment-source-v1', 'source': design,
                        'geometry': ('columns', 2, {'bp_index': ('list', [1])})})
    buffer = SharedMemory(create=True, size=len(raw))
    try:
        buffer.buf[:] = raw
        received, records = read_source(buffer.name, len(raw), with_geometry=True)
        assert received == design
        assert records is None
    finally:
        buffer.close()
        buffer.unlink()


@pytest.mark.slow
@pytest.mark.parametrize('fast', [True, False], ids=['viewer', 'export'])
def test_scoped_root_atoms_and_bonds_equal_full_native_emission(fast, monkeypatch):
    from experiments.nanoparticle_multi_distal_review import source
    from backend.core import atomistic
    from backend.core.overhang_root_constraints import overhang_root_bond
    from tests.test_overhang_root_emission import assert_native_endpoint_emission
    design, selections = source(2)
    native = atomistic.build_atomistic_model
    scopes = []
    def observed(current, **kwargs):
        scopes.append(kwargs.get('_emit_strand_ids'))
        return assert_native_endpoint_emission(native, current, kwargs)
    monkeypatch.setattr(atomistic, 'build_atomistic_model', observed)
    for overhang, _ in selections:
        assert overhang_root_bond(design, overhang, fast_bridges=fast).length_nm > 0
    assert all(scope is not None and len(scope) == 1 for scope in scopes)
