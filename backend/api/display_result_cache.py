"""Disposable persistent API display results, never construction/proof inputs.

Automatic population does not rewrite a part, its recipe, or its molecular
reference. A cache miss always uses the existing native geometry provider.
"""
from contextlib import closing
from functools import lru_cache
from hashlib import sha256
import logging
import os
from pathlib import Path
import sqlite3
from time import monotonic, sleep
import zlib

from appdirs import user_cache_dir
import orjson

_MAX_RAW = 64 * 1024**2
_MAX_DISK = 512 * 1024**2
_FIELDS = frozenset({'nucleotides', 'nucleotides_compact', 'helix_axes',
                     'straight_positions_by_helix', 'straight_helix_axes'})
_LOG = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def provider_version():
    """Invalidate even across uncommitted provider changes and library upgrades.

Conservatively hash all core source/data rather than maintaining an incomplete
list of geometry dependencies. Evaluated once per server process; reload owns
code changes, as it does for the geometry providers themselves.
"""
    root = Path(__file__).resolve().parents[2]
    files = list((root / 'backend/core').rglob('*.py'))
    files += [p for p in (root / 'backend/data').rglob('*') if p.is_file()]
    files += [root / 'uv.lock', Path(__file__).resolve(), root / 'backend/api/crud.py',
              root / 'backend/api/corner_projection_worker.py',
              root / 'backend/api/attachment_display_transition.py']
    digest = sha256(b'nadoc-display-result-v1')
    for path in sorted(files):
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def cache_path():
    configured = os.environ.get('NADOC_DISPLAY_CACHE_DIR')
    # Tests must explicitly opt into disposable storage, never the user's cache.
    if configured is None and os.environ.get('PYTEST_CURRENT_TEST'):
        return None
    return Path(configured or user_cache_dir('NADOC')) / 'display-results.sqlite3'


def _connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=.1)
    try:
        # WAL keeps verified readers available while a cache writer commits.
        # Do not request a journal-mode transition on an already configured DB:
        # that operation itself needs a writer lock during concurrent startup.
        deadline = monotonic() + .1
        while True:
            try:
                if db.execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
                    db.execute('PRAGMA journal_mode=WAL')
                break
            except sqlite3.OperationalError as error:
                # WAL conversion may return BUSY immediately instead of using
                # SQLite's busy timeout when several fresh processes arrive.
                code = getattr(error, 'sqlite_errorcode', 0) & 0xff
                if code not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or monotonic() >= deadline:
                    raise
                sleep(.005)
        db.execute('CREATE TABLE IF NOT EXISTS results '
                   '(key TEXT PRIMARY KEY, digest TEXT, payload BLOB, touched REAL)')
    except BaseException:
        # The caller cannot close a handle that initialization never returned.
        db.close()
        raise
    return db


class DisplayResult:
    """An exact design + request variant, with caller-owned JSON results."""

    def __init__(self, design, **options):
        self.key = None
        self.path = cache_path()
        self.status = 'disabled'
        if self.path is None:
            return
        try:
            from backend.core.corner_seam_placement import corner_insert_links
            # Include presentation and physical references conservatively. Only
            # bookkeeping and recovery are excluded; Corner history ownership is
            # represented by the exact ordered set of recognized seam links.
            data = design.model_dump(mode='json', exclude={
                'id', 'metadata', 'feature_log', 'recipe_root', 'document_history',
                'feature_log_cursor', 'feature_log_sub_cursor', 'loadouts',
                'active_loadout_id', 'last_editable_loadout_id', 'input_sources',
                'repair_draft'})
            data['corner_links'] = [link.id for link in corner_insert_links(design)]
            from backend.core.scaffold_corner_preservation import source_key
            data['scaffold_corner_source'] = source_key(design)
            self.key = sha256(orjson.dumps([provider_version(), options, data],
                                          option=orjson.OPT_SORT_KEYS)).hexdigest()
            self.status = 'miss'
        except (OSError, ValueError, TypeError):
            _LOG.warning('Display cache identity unavailable; using native geometry.', exc_info=True)

    def load(self):
        if self.key is None:
            return None
        try:
            with closing(_connect(self.path)) as db:
                row = db.execute('SELECT digest, payload FROM results WHERE key=? '
                                 'AND length(payload)<=?', (self.key, _MAX_RAW)).fetchone()
                if row is None:
                    return None
                decoder = zlib.decompressobj()
                raw = decoder.decompress(row[1], _MAX_RAW + 1)
                if (len(raw) > _MAX_RAW or not decoder.eof or decoder.unused_data
                        or sha256(raw).hexdigest() != row[0]):
                    return None
                value = orjson.loads(raw)
                if (not isinstance(value, dict) or not set(value) <= _FIELDS
                        or not isinstance(value.get('helix_axes'), list)
                        or not ('nucleotides' in value or 'nucleotides_compact' in value)):
                    return None
                # Eviction bookkeeping must never turn a verified hit into an
                # expensive native rebuild while another request is saving.
                try:
                    db.execute('PRAGMA busy_timeout=0')
                    with db:
                        db.execute("UPDATE results SET touched=julianday('now') WHERE key=? AND touched<julianday('now')-1.0/1440", (self.key,))
                except sqlite3.Error:
                    _LOG.debug('Display cache hit retained without eviction timestamp refresh.', exc_info=True)
            self.status = 'hit'
            return value
        except (OSError, sqlite3.Error, ValueError, TypeError, zlib.error):
            _LOG.warning('Display cache unreadable; using native geometry.', exc_info=True)
            return None

    def save(self, response):
        if self.key is None:
            return
        try:
            raw = orjson.dumps({k: v for k, v in response.items() if k in _FIELDS},
                               option=orjson.OPT_SERIALIZE_NUMPY)
            if len(raw) > _MAX_RAW:
                self.status = 'oversize'
                return
            payload = zlib.compress(raw, level=1)
            with closing(_connect(self.path)) as db, db:
                db.execute("INSERT OR REPLACE INTO results VALUES (?, ?, ?, julianday('now'))",
                           (self.key, sha256(raw).hexdigest(), payload))
                # SQLite reuses freed pages; bounded logical storage and bounded
                # entries avoid an ever-growing collection of past revisions.
                rows = db.execute('SELECT key, length(payload) FROM results ORDER BY touched DESC').fetchall()
                total = 0
                for index, (key, size) in enumerate(rows):
                    total += size
                    if total > _MAX_DISK or index >= 256:
                        db.execute('DELETE FROM results WHERE key=?', (key,))
            self.status = 'stored'
        except (OSError, sqlite3.Error, ValueError, TypeError):
            self.status = 'unavailable'
            _LOG.warning('Display cache could not be saved; geometry remains available.', exc_info=True)
