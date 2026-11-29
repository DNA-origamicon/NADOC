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
        Path(__file__),
        root / "backend/api/corner_background_geometry.py",
        root / "backend/api/corner_background_worker.py",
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
    paths += list((Path(__file__).parent / "corner_tables/square-v1").glob("*"))
    # Include runtime code as well as the immutable numeric table.
    digest = sha256()
    for path in sorted(paths):
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def applies(design):
    from backend.core.corner_seam_placement import corner_insert_links

    return design.atomistic_reference is None and bool(corner_insert_links(design))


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
    db.execute(
        "CREATE TABLE IF NOT EXISTS results (key TEXT PRIMARY KEY, status TEXT, payload BLOB, digest TEXT, touched REAL)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS models (key TEXT PRIMARY KEY, payload BLOB, digest TEXT)"
    )
    return db


def save(key, value):
    model = value.get("model")
    value = {k: v for k, v in value.items() if k != "model"}
    raw = orjson.dumps(value, option=orjson.OPT_SERIALIZE_NUMPY)
    if len(raw) > LIMIT:
        raise ValueError("Corner derived result exceeds its memory budget")
    with closing(_connect()) as db, db:
        if model is not None:
            model_raw = orjson.dumps(model)
            if len(model_raw) > LIMIT:
                raise ValueError("Corner model exceeds its memory budget")
            db.execute(
                "INSERT OR REPLACE INTO models VALUES (?, ?, ?)",
                (key, zlib.compress(model_raw, 1), sha256(model_raw).hexdigest()),
            )
        db.execute(
            "INSERT OR REPLACE INTO results VALUES (?, ?, ?, ?, julianday('now'))",
            (key, value["status"], zlib.compress(raw, 1), sha256(raw).hexdigest()),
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
    from backend.core.atomistic import Atom, AtomisticModel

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
    model = orjson.loads(raw)
    return AtomisticModel(
        [Atom(**a) for a in model["atoms"]],
        [tuple(edge) for edge in model["bonds"]],
        model["warnings"],
    )
