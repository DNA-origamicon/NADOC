"""Bounded background queue. Results update derived display only, never state."""

from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Event, RLock, Thread
from time import monotonic

from backend.library.corner_runtime_store import applies, key_for, load, save

_lock = RLock()
_jobs = OrderedDict()
_errors = OrderedDict()
_thread = None
MAX_JOBS = 8
TIME_LIMIT = 600


@dataclass
class Job:
    key: str
    design: object
    cancelled: Event = field(default_factory=Event)


def _run():
    global _thread
    from backend.api.corner_background_worker import CornerBackgroundWorker

    while True:
        with _lock:
            queued = next(
                ((doc, j) for doc, j in _jobs.items() if j.design is not None), None
            )
            if queued is None:
                _thread = None
                return
            doc, job = queued
            design = job.design
            job.design = None
        worker = None
        try:
            worker = CornerBackgroundWorker(design, job.key)
            worker.start()
            deadline = monotonic() + TIME_LIMIT
            while not worker.wait(0.1):
                if job.cancelled.is_set():
                    break
                if monotonic() > deadline:
                    raise TimeoutError(
                        "Corner checking exceeded its time budget. Retry or review the corner."
                    )
            if not job.cancelled.is_set():
                result = worker.result()
                if result["issues"]:
                    raise ValueError(
                        result["issues"][0].get("detail", "Corner worker failed")
                    )
        except Exception as error:
            if not job.cancelled.is_set():
                failure = {"status": "issues", "detail": str(error)[:2048]}
                with _lock:
                    _errors[job.key] = failure
                    while len(_errors) > 32:
                        _errors.popitem(last=False)
                try:
                    save(job.key, {**(load(job.key) or {}), **failure})
                except Exception:
                    pass  # The in-memory failure still reaches the toast if disk storage failed.
        finally:
            if worker is not None:
                # Retain the single execution slot until process and buffers are gone.
                while True:
                    try:
                        worker.close()
                        break
                    except Exception:
                        Event().wait(0.1)
            with _lock:
                if _jobs.get(doc) is job:
                    del _jobs[doc]


def ensure(design, *, retry=False):
    from backend.api.doc_context import get_current_doc

    global _thread
    if not applies(design):
        cancel_document(get_current_doc())
        return None
    key = key_for(design)
    if retry:
        with _lock:
            _errors.pop(key, None)
    status = _errors.get(key, {}).get("status") or load(key, status_only=True)
    if not retry and status in ("validated", "issues"):
        cancel_document(get_current_doc())
        return key
    doc = get_current_doc()
    with _lock:
        old = _jobs.get(doc)
        if old and old.key == key and not old.cancelled.is_set():
            return key
        if len(_jobs) >= MAX_JOBS and old is None:
            # No unbounded snapshot queue. A later status poll retries admission.
            return key
        if old:
            old.cancelled.set()
        if retry:
            save(
                key,
                {
                    **(load(key) or {}),
                    "status": "queued",
                    "detail": "Retrying corner checks.",
                },
            )
        _jobs[doc] = Job(key, design.model_copy(deep=True))
        if _thread is None:
            _thread = Thread(
                target=_run, name="corner-background-supervisor", daemon=True
            )
            _thread.start()
    return key


def cancel_document(doc):
    with _lock:
        job = _jobs.pop(doc, None)
        if job:
            job.cancelled.set()


def display(design):
    key = ensure(design)
    if key is None:
        return None
    value = (
        load(key)
        or {
            "status": "queued",
            "detail": "Checking corner geometry; placement may change.",
        }
    )
    value = {**value, **_errors.get(key, {})}
    from backend.api.corner_background_geometry import geometry

    packet = value.get("geometry") or geometry(design)
    return {**packet, "corner_background": summary(key, value)}


def summary(key, value):
    return {
        "key": key,
        "version": key + ":" + value["status"],
        **{
            k: v
            for k, v in value.items()
            if k in ("status", "detail", "elapsed_seconds", "screen")
        },
    }


def inspect(design, known_version=None, *, retry=False):
    key = ensure(design, retry=retry)
    if key is None:
        return {"corner_background": None}
    status = (
        _errors.get(key, {}).get("status") or load(key, status_only=True) or "queued"
    )
    if known_version == key + ":" + status:
        return {
            "corner_background": {
                "key": key,
                "version": known_version,
                "status": status,
            }
        }
    value = (
        load(key)
        or {
            "status": "queued",
            "detail": "Checking corner geometry; placement may change.",
        }
    )
    value = {**value, **_errors.get(key, {})}
    return {"corner_background": summary(key, value), **(value.get("geometry") or {})}


def require_validated(design):
    if applies(design) and load(key_for(design), status_only=True) != "validated":
        from fastapi import HTTPException

        ensure(design)
        raise HTTPException(
            409,
            detail="Corner geometry is still provisional or needs review. Finish Corner validation before geometry-dependent export or simulation.",
        )


def shutdown():
    """Cancel queued snapshots and reap the active child on server/test shutdown."""
    with _lock:
        for job in _jobs.values():
            job.cancelled.set()
        _jobs.clear()
        thread = _thread
    if thread is not None:
        thread.join(timeout=5)
        if thread.is_alive():
            raise RuntimeError("Corner worker cleanup has not completed")

    with _lock:
        _errors.clear()
