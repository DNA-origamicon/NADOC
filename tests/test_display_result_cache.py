"""Persistent display reuse must not bypass authoring or invoke cold providers."""
import gzip
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from backend.api import crud, headless_build as hb, state
from backend.api import display_result_cache as cache
from backend.core.models import Design, LatticeType


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))


@pytest.fixture
def source():
    return hb.build_bundle([[0, 0]], 12, lattice=LatticeType.HONEYCOMB)


def geometry():
    return crud.get_geometry(apply_deformations=True, helix_ids=None, measured_positioning=True)


def test_restart_reuses_exact_payload_without_any_geometry(source, monkeypatch):
    with hb.scratch_session():
        state.load_design(source)
        before = source.model_dump_json()
        first = geometry()
        assert first.headers['x-nadoc-display-cache'] == 'stored'
        # A genuinely fresh interpreter must retrieve the persisted result.
        script = '''
import sys
from backend.api.display_result_cache import DisplayResult
from backend.core.models import Design
import orjson
source = Design.model_validate_json(sys.stdin.read())
value = DisplayResult(source, route='geometry', deformed=True, measured=True).load()
assert value is not None
sys.stdout.buffer.write(orjson.dumps(value))
'''
        child = subprocess.run([sys.executable, '-c', script], input=before.encode(),
                               capture_output=True, check=True, timeout=30)
        assert json.loads(child.stdout) == json.loads(first.body)
        def forbidden(*args, **kwargs):
            pytest.fail('Cached display must not call geometry providers')
        for name in ('_geometry_for_helices', 'deformed_helix_axes', '_positions_for_design'):
            monkeypatch.setattr(crud, name, forbidden)
        from backend.api import corner_projection_worker
        monkeypatch.setattr(corner_projection_worker, 'prepare_corner_display_pair', forbidden)
        second = geometry()
        assert second.headers['x-nadoc-display-cache'] == 'hit'
        assert json.loads(second.body) == json.loads(first.body)
        assert source.model_dump_json() == before


def test_identity_ignores_rename_but_invalidates_pose_sequence_and_provider(source, monkeypatch):
    original = cache.DisplayResult(source, route='geometry').key
    renamed = source.model_copy(update={'metadata': source.metadata.model_copy(update={'name': 'Renamed'})})
    assert cache.DisplayResult(renamed, route='geometry').key == original
    moved = source.model_copy(update={'cluster_transforms': []})
    assert cache.DisplayResult(moved, route='geometry').key != original
    strand = source.strands[0].model_copy(update={'sequence': 'A' * 12})
    sequenced = source.model_copy(update={'strands': [strand, *source.strands[1:]]})
    assert cache.DisplayResult(sequenced, route='geometry').key != original
    assert cache.DisplayResult(source, route='geometry', deformed=False).key != original
    monkeypatch.setattr(cache, 'provider_version', lambda: 'changed-provider')
    assert cache.DisplayResult(source, route='geometry').key != original


def test_corrupt_cache_falls_back_and_readonly_failure_does_not_block(source, monkeypatch):
    with hb.scratch_session():
        state.load_design(source)
        first = geometry()
        with sqlite3.connect(cache.cache_path()) as db:
            db.execute("UPDATE results SET payload=x'0001'")
        assert json.loads(geometry().body) == json.loads(first.body)
        monkeypatch.setattr(cache, '_connect', lambda path: (_ for _ in ()).throw(OSError('readonly')))
        assert json.loads(geometry().body) == json.loads(first.body)


def test_embedded_cache_does_not_restore_old_validation_or_document(source):
    from backend.core.validator import validate_design
    with hb.scratch_session():
        state.load_design(source)
        report = validate_design(source)
        first = crud._design_response_with_geometry(source, report, compact_deformed=True)
        renamed = source.model_copy(update={'metadata': source.metadata.model_copy(update={'name': 'Current name'})})
        second = crud._design_response_with_geometry(renamed, report, compact_deformed=True)
        assert second['design']['metadata']['name'] == 'Current name'
        assert first['nucleotides_compact'] == second['nucleotides_compact']
        # Cache contains display only, never a saved validation/proof verdict.
        saved = cache.DisplayResult(source, route='embedded', compact=True, straight=None, measured=True).load()
        assert set(saved) <= cache._FIELDS


def test_bounded_storage_and_decompression(source, monkeypatch):
    item = cache.DisplayResult(source, route='test')
    value = {'nucleotides': [], 'helix_axes': []}
    item.save(value)
    assert item.load() == value
    monkeypatch.setattr(cache, '_MAX_RAW', 8)
    assert item.load() is None
    item.save(value)
    assert item.status == 'oversize'
    monkeypatch.setattr(cache, '_MAX_RAW', 1000)
    monkeypatch.setattr(cache, '_MAX_DISK', 1)
    item.save(value)
    assert item.load() is None


@pytest.mark.slow
def test_real_corner_cache_matches_cold_display_and_bypasses_fits(monkeypatch):
    # Exercise the persistent-display fallback itself. The newer asynchronous
    # Corner dispatcher owns a separate cache and is covered by its worker and
    # handoff tests; it deliberately returns no generic display-cache header.
    monkeypatch.setattr('backend.api.corner_background.display', lambda _, **kwargs: None)
    # Read existing evidence only: no generated or published part snapshot.
    path = Path('frontend/src/ui/geometry_review_data/corner-closure.json.gz')
    with gzip.open(path, 'rt') as stream:
        source = Design.model_validate(json.load(stream)['controls']['hc2']['candidate_design'])
    from backend.core.atomistic_cache import clear_atomistic_cache
    from backend.core.corner_seam_cache import clear_fit_cache
    from backend.core.corner_seam_projection import clear_projection_cache
    with hb.scratch_session():
        state.load_design(source)
        before = source.model_dump_json()
        first = geometry()
        clear_atomistic_cache()
        clear_fit_cache()
        clear_projection_cache()
        def forbidden(*args, **kwargs):
            pytest.fail('Persistent Corner display attempted molecular reconstruction')
        from backend.api import corner_projection_worker
        monkeypatch.setattr(corner_projection_worker, 'prepare_corner_display_pair', forbidden)
        monkeypatch.setattr(crud, '_geometry_for_helices', forbidden)
        second = geometry()
        assert second.headers['x-nadoc-display-cache'] == 'hit'
        assert json.loads(first.body) == json.loads(second.body)
        assert source.model_dump_json() == before


def test_partial_requests_never_return_or_poison_full_cache(source):
    with hb.scratch_session():
        state.load_design(source)
        full = geometry()
        partial = crud.get_geometry(apply_deformations=True,
                                    helix_ids=source.helices[0].id, measured_positioning=True)
        assert partial.headers['x-nadoc-display-cache'] == 'partial'
        assert json.loads(partial.body)['partial_geometry'] is True
        again = geometry()
        assert again.headers['x-nadoc-display-cache'] == 'hit'
        assert json.loads(again.body) == json.loads(full.body)


def test_returned_values_do_not_alias_saved_result(source):
    item = cache.DisplayResult(source, route='test')
    item.save({'nucleotides': [{'backbone_position': [1., 2., 3.]}], 'helix_axes': []})
    first = item.load()
    first['nucleotides'][0]['backbone_position'][0] = 999
    assert item.load()['nucleotides'][0]['backbone_position'][0] == 1.


def test_locked_initialization_closes_connection_and_recovers(tmp_path, monkeypatch):
    path = tmp_path / 'contended.sqlite3'
    connect = sqlite3.connect
    opened = []

    def tracked_connect(*args, **kwargs):
        db = connect(*args, **kwargs)
        opened.append(db)
        return db

    # A real independent writer holds the fresh schema unavailable beyond the
    # disposable cache's short wait. Retain the failed handle so GC cannot hide
    # an initialization leak.
    blocker = connect(path)
    try:
        blocker.execute('BEGIN EXCLUSIVE')
        monkeypatch.setattr(cache.sqlite3, 'connect', tracked_connect)
        with pytest.raises(sqlite3.OperationalError, match='locked'):
            cache._connect(path)
        assert len(opened) == 1
        with pytest.raises(sqlite3.ProgrammingError, match='closed'):
            opened[0].execute('SELECT 1')
        blocker.rollback()
        recovered = cache._connect(path)
        try:
            assert recovered.execute('SELECT count(*) FROM results').fetchone() == (0,)
        finally:
            recovered.close()
    finally:
        blocker.close()
        for db in opened:
            db.close()


def test_writer_does_not_discard_a_valid_cache_hit(source):
    item = cache.DisplayResult(source)
    payload = {'nucleotides': [], 'helix_axes': []}
    item.save(payload)
    blocker = sqlite3.connect(item.path)
    try:
        blocker.execute('BEGIN IMMEDIATE')
        assert item.load() == payload
        assert item.status == 'hit'
    finally:
        blocker.rollback()
        blocker.close()


def test_exclusive_cache_writer_does_not_block_existing_readers(source):
    item = cache.DisplayResult(source)
    payload = {'nucleotides': [], 'helix_axes': []}
    item.save(payload)
    blocker = sqlite3.connect(item.path)
    try:
        blocker.execute('BEGIN EXCLUSIVE')
        blocker.execute('UPDATE results SET touched=0')
        assert item.load() == payload
    finally:
        blocker.rollback()
        blocker.close()


def test_concurrent_fresh_initialization(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    path = tmp_path / 'fresh.sqlite3'
    barrier = Barrier(8)
    def connect(_):
        barrier.wait(timeout=5)
        db = cache._connect(path)
        try:
            return db.execute('SELECT count(*) FROM results').fetchone()[0]
        finally:
            db.close()
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(connect, range(8))) == [0] * 8


def test_fresh_initialization_across_processes(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    path = tmp_path / 'multi-process.sqlite3'
    script = '''
import sys
from backend.api.display_result_cache import _connect
from pathlib import Path
print('ready', flush=True)
sys.stdin.readline()
db = _connect(Path(sys.argv[1]))
try:
    assert db.execute('SELECT count(*) FROM results').fetchone() == (0,)
finally:
    db.close()
'''
    barrier = Barrier(4)
    def worker(_):
        with subprocess.Popen([sys.executable, '-c', script, str(path)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True) as process:
            try:
                assert process.stdout.readline().strip() == 'ready'
                barrier.wait(timeout=20)
                _, errors = process.communicate('\n', timeout=20)
                assert process.returncode == 0, errors
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(worker, range(4)))


def test_corner_switch_reuses_compact_geometry_without_rebuilding(source, monkeypatch):
    from backend.api import corner_background as corner
    from backend.core.design_geometry import _geometry_for_design
    packet = {'nucleotides': _geometry_for_design(source), 'helix_axes': []}
    monkeypatch.setattr(corner, 'ensure', lambda _: 'corner-key')
    monkeypatch.setattr(corner, 'load', lambda _: {'status': 'complete'})
    monkeypatch.setattr('backend.core.scaffold_corner_preservation.source_key', lambda _: None)
    calls = []
    monkeypatch.setattr('backend.api.corner_background_geometry.geometry',
                        lambda *args, **kwargs: calls.append(1) or packet)
    first = corner.display(source, compact=True)
    second = corner.display(source, compact=True)
    assert first == second
    assert 'nucleotides_compact' in second and 'nucleotides' not in second
    assert calls == [1]
    assert 'nucleotides' in packet  # Caller-owned geometry was not modified.


def test_initial_display_skips_cache_io_and_restores_gc_on_encoding_failure(source, monkeypatch):
    import gc
    import orjson
    with hb.scratch_session():
        state.load_design(source)
        expected = orjson.loads(geometry().body)
        before = source.model_dump_json()
        def forbidden(*a, **kw):
            raise AssertionError('Initial display must not read or populate disposable cache')
        monkeypatch.setattr(cache, 'DisplayResult', forbidden)
        result = crud.get_geometry(apply_deformations=True, helix_ids=None,
            measured_positioning=True, defer_corner_rebuild=True, wire_format='json')
        assert orjson.loads(result.body) == expected
        assert result.headers['x-nadoc-display-cache'] == 'deferred'
        assert gc.isenabled()
        def failed_encoding(*a, **kw):
            assert not gc.isenabled()
            raise ValueError('encoding failed')
        monkeypatch.setattr('backend.api.part_geometry_response.response', failed_encoding)
        with pytest.raises(ValueError, match='encoding failed'):
            crud.get_geometry(apply_deformations=True, helix_ids=None,
                measured_positioning=True, defer_corner_rebuild=True, wire_format='json')
        assert gc.isenabled()
        assert source.model_dump_json() == before
