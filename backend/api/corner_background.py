"""Bounded background queue. Results update derived display only, never state."""

from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Event, RLock, Thread
from time import monotonic

from backend.library.corner_runtime_store import applies, key_for, load, save
from backend.api.corner_completion import COMPLETE_STATUSES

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
                failure = {"status": "issues", "retryable": True, "detail": str(error)[:2048]}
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
    cached_status = load(key, status_only=True)
    status = cached_status if cached_status in COMPLETE_STATUSES else _errors.get(key, {}).get("status") or cached_status
    if not retry and status in (*COMPLETE_STATUSES, "issues"):
        cancel_document(get_current_doc())
        return key
    if not retry:
        from backend.core.corner_solved_projection import reuse_status
        reused = reuse_status(design, key)
        if reused is not None:
            save(key, reused)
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


def display(design, *, compact=False, defer_native=False):
    # Opening may display the existing canonical base-level representation
    # immediately. The post-display status reader owns worker admission; do not
    # launch a second atomistic reconstruction alongside the foreground load.
    key = (key_for(design) if applies(design) else None) if defer_native else ensure(design)
    if key is None:
        return None
    value = (
        load(key)
        or {
            "status": "queued",
            "detail": "Checking corner geometry; placement may change.",
        }
    )
    if value.get("status") not in COMPLETE_STATUSES:
        value = {**value, **_errors.get(key, {})}
    from backend.api.corner_background_geometry import geometry

    from backend.core.scaffold_corner_preservation import source_key
    packet = value.get("geometry")
    display_cache = None
    if not packet and not defer_native:
        from backend.api.display_result_cache import DisplayResult
        display_cache = DisplayResult(design, route="corner-loadout", corner_key=key,
            status=value.get("status"), compact=compact, defer_native=defer_native)
        packet = display_cache.load()
    if not packet:
        native_corners = not defer_native and source_key(design) is not None
        if native_corners:
            # Preserve the same exact landmarks without fitting hundreds of
            # thousands of atoms in the editing server. Ordinary straight-view
            # records below do not need a second atomistic projection.
            from backend.api.corner_projection_worker import prepare_corner_display_pair
            prepare_corner_display_pair(design, include_straight=False)
        packet = geometry(design, native_corners=native_corners, defer_extensions=defer_native)
    if compact and 'nucleotides' in packet:
        from backend.core.design_geometry import _compact_geometry_from_nucleotides
        packet = {**packet, 'nucleotides_compact': _compact_geometry_from_nucleotides(packet['nucleotides'])}
        packet.pop('nucleotides')
    if display_cache is not None and display_cache.status != 'hit':
        display_cache.save(packet)
    return {**packet, "corner_background": summary(key, value)}


def summary(key, value):
    return {
        "key": key,
        "version": key + ":" + value["status"],
        **{
            k: v
            for k, v in value.items()
            if k in ("status", "detail", "elapsed_seconds", "screen", "diagnostics", "validation_scope", "retryable")
        },
    }


def inspect(design, known_version=None, *, retry=False):
    key = ensure(design, retry=retry)
    if key is None:
        return {"corner_background": None}
    cached_status = load(key, status_only=True)
    status = cached_status if cached_status in COMPLETE_STATUSES else _errors.get(key, {}).get("status") or cached_status or "queued"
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
    if value.get("status") not in COMPLETE_STATUSES:
        value = {**value, **_errors.get(key, {})}
    return {"corner_background": summary(key, value), **(value.get("geometry") or {})}


def geometry_review_advisory(design):
    """Report existing findings without gating or initiating job/export/test work.

    Simulations and diagnostic tests are themselves geometry-validation tools.
    This does not mark an unreviewed model validated or apply candidate geometry.
    """
    try:
        if not applies(design):
            return None
        key = key_for(design)
        value = load(key) or {'status': 'not_checked',
                             'detail': 'Corner geometry has not been reviewed.'}
        return {**summary(key, value), 'advisory': True}
    except Exception as error:
        return {'status': 'unavailable', 'advisory': True,
                'detail': 'Corner review unavailable: ' + str(error)[:1024]}


def require_validated(design):
    """Compatibility entry point: geometry review is advisory, never a gate."""
    return geometry_review_advisory(design)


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
