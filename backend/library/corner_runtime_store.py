"""Disposable, content-bound Corner display/validation results. Never topology."""

from contextlib import closing
from hashlib import sha256
from functools import lru_cache
from pathlib import Path
import os
import sqlite3
import zlib

import orjson
from appdirs import user_cache_dir

LIMIT = 96 * 1024**2


@lru_cache(maxsize=1)
def runtime_version():
    root = Path(__file__).resolve().parents[2]
    paths = [
        Path(__file__).resolve(),
        Path(__file__).resolve().with_name("corner_model_codec.py"),
        root / "backend/api/corner_background_geometry.py",
        root / "backend/api/corner_background_worker.py",
        root / "backend/api/corner_validation_diagnostics.py",
        root / "backend/api/corner_completion.py",
        root / "backend/api/scaffold_corner_display.py",
        root / "backend/api/part_scaffold_join_geometry.py",
        root / "backend/api/part_corner_join_commands.py",
    ]
    paths += [
        root / "experiments" / name
        for name in (
            "corner_lookup.py",
            "corner_lookup_fast.py",
            "corner_lookup_repair.py",
            "corner_endpoint_templates.py",
            "corner_fast_fit.py",
            "square_corner_units.py",
        )
    ]
    paths += list((Path(__file__).resolve().parent / "corner_tables/square-v1").glob("*"))
    from backend.library.corner_preview_library import library_root
    paths += [library_root() / 'manifest.json',
        root / 'backend/library/corner_preview_library.py',
        root / 'backend/library/corner_validated_result.py',
        root / 'backend/api/corner_library_preview.py',
        root / 'experiments/corner_campaign_repair.py',
        root / 'scripts/study_corner_angle_library.py',
        root / 'scripts/benchmark_corner_warm_start.py']
    # Include runtime code as well as the immutable numeric table.
    digest = sha256()
    # Uvicorn's relative --app-dir and spawned workers can import identical
    # files through different path spellings. Identity must bind file contents,
    # not that launch-dependent ordering.
    for path in sorted(path.resolve() for path in paths):
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def applies(design):
    from backend.core.corner_seam_placement import corner_insert_links

    return design.atomistic_reference is None and (
        bool(corner_insert_links(design)) or any(e.sequence for e in design.extensions))


def key_for(design):
    from backend.api.display_result_cache import provider_version
    from backend.core.corner_seam_placement import corner_insert_links

    data = design.model_dump(
        mode="json",
        exclude={
            "id",
            "name",
            "metadata",
            "feature_log",
            "recipe_root",
            "document_history",
            "feature_log_cursor",
            "feature_log_sub_cursor",
            "loadouts",
            "active_loadout_id",
            "last_editable_loadout_id",
            "input_sources",
            "repair_draft",
        },
    )
    data["corner_links"] = [link.id for link in corner_insert_links(design)]
    from backend.core.scaffold_corner_preservation import source_key
    data["scaffold_corner_source"] = source_key(design)
    return sha256(
        orjson.dumps(
            [provider_version(), runtime_version(), data], option=orjson.OPT_SORT_KEYS
        )
    ).hexdigest()


def _connect():
    root = os.environ.get("NADOC_DISPLAY_CACHE_DIR")
    if root is None and os.environ.get("PYTEST_CURRENT_TEST"):
        raise ValueError("Corner runtime tests require isolated display storage")
    path = Path(root or user_cache_dir("NADOC")) / "corner-runtime.sqlite3"
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=2)
    try:
        db.execute(
            "CREATE TABLE IF NOT EXISTS results (key TEXT PRIMARY KEY, status TEXT, payload BLOB, digest TEXT, touched REAL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS models (key TEXT PRIMARY KEY, payload BLOB, digest TEXT)"
        )
    except sqlite3.Error:
        db.close()
        raise
    return db


def _save(key, value):
    model = value.get("model")
    value = {k: v for k, v in value.items() if k != "model"}
    raw = orjson.dumps(value, option=orjson.OPT_SERIALIZE_NUMPY)
    if len(raw) > LIMIT:
        raise ValueError("Corner derived result exceeds its memory budget")
    model_payload = None
    if model is not None:
        from backend.library.corner_model_codec import encode

        model_raw = orjson.dumps(encode(model), option=orjson.OPT_SERIALIZE_NUMPY)
        if len(model_raw) > LIMIT:
            raise ValueError("Corner model exceeds its memory budget")
        model_payload = (key, zlib.compress(model_raw, 1), sha256(model_raw).hexdigest())
    payload = zlib.compress(raw, 1)
    # Encoding/compression can be expensive; hold the writer lock only for SQL.
    with closing(_connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT status FROM results WHERE key=?', (key,)).fetchone()
        if old and old[0] == 'validated' and value['status'] != 'validated':
            return
        if model_payload is not None:
            db.execute("INSERT OR REPLACE INTO models VALUES (?, ?, ?)", model_payload)
        db.execute(
            "INSERT OR REPLACE INTO results VALUES (?, ?, ?, ?, julianday('now'))",
            (key, value["status"], payload, sha256(raw).hexdigest()),
        )
        total = 0
        for index, (identity, size) in enumerate(
            db.execute(
                "SELECT r.key,length(r.payload)+coalesce(length(m.payload),0) FROM results r LEFT JOIN models m ON r.key=m.key ORDER BY r.touched DESC"
            ).fetchall()
        ):
            total += size
            if index >= 32 or total > 512 * 1024**2:
                db.execute("DELETE FROM results WHERE key=?", (identity,))
                db.execute("DELETE FROM models WHERE key=?", (identity,))


def save(key, value):
    # Optional display storage must never reject an authoring/display result.
    # A concurrent writer or unavailable disk simply leaves this key uncached.
    try:
        _save(key, value)
    except (OSError, sqlite3.Error):
        return False
    return True


def _load(key, *, status_only=False):
    with closing(_connect()) as db:
        columns = "status" if status_only else "status,payload,digest"
        row = db.execute(
            f"SELECT {columns} FROM results WHERE key=?", (key,)
        ).fetchone()
    if row is None:
        return None
    if status_only:
        return row[0]
    decoder = zlib.decompressobj()
    raw = decoder.decompress(row[1], LIMIT + 1)
    if (
        len(raw) > LIMIT
        or not decoder.eof
        or decoder.unused_data
        or sha256(raw).hexdigest() != row[2]
    ):
        raise ValueError("Invalid Corner derived result")
    return orjson.loads(raw)


def load(key, *, status_only=False):
    # This store is disposable. A damaged/unavailable cache is a miss, never a
    # failed authoring transaction after its topology has already committed.
    try:
        return _load(key, status_only=status_only)
    except (OSError, sqlite3.Error, zlib.error, ValueError):
        return None


def validated_model(design):
    if (
        os.environ.get("NADOC_CORNER_WORKER") == "1"
        or (
            os.environ.get("PYTEST_CURRENT_TEST")
            and not os.environ.get("NADOC_DISPLAY_CACHE_DIR")
        )
        or not applies(design)
    ):
        return None
    key = key_for(design)
    if load(key, status_only=True) != "validated":
        return None
    from backend.library.corner_model_codec import decode

    with closing(_connect()) as db:
        row = db.execute(
            "SELECT payload,digest FROM models WHERE key=?", (key,)
        ).fetchone()
    if row is None:
        return None
    decoder = zlib.decompressobj()
    raw = decoder.decompress(row[0], LIMIT + 1)
    if (
        len(raw) > LIMIT
        or not decoder.eof
        or decoder.unused_data
        or sha256(raw).hexdigest() != row[1]
    ):
        raise ValueError("Invalid cached Corner model")
    return decode(orjson.loads(raw))
