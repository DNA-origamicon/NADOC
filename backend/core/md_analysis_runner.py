"""Killable, deduplicated runner for heavy MD trajectory analysis.

Trajectory / RMSF / surface analysis reads a live, *growing* 1M-atom DCD through
MDAnalysis, which re-scans the whole file to recompute frame offsets and can stall
for minutes inside a single C call.  Run in the request thread it is uncancellable:
toggling the view off leaves the work running, and repeated toggles pile up workers
that pin every core and exhaust RAM until the dev server looks hung.

This module runs each analysis in a dedicated **spawn** subprocess that becomes its
own session leader (``os.setsid``), so cancelling kills the whole process group —
including any worker processes the analysis libraries spawned internally.  Work is
keyed by ``(job_id, kind)``: starting a new analysis supersedes (kills) the previous
one for that view, a hard timeout bounds run-away calls, and an explicit
``cancel()`` (wired to the frontend toggle-off) tears it down immediately.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import multiprocessing
import os
import pickle
import signal
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Optional

# spawn (not fork): the uvicorn worker is multi-threaded, and forking a threaded
# process can deadlock the child — exactly the failure that wedged the server.
_CTX = multiprocessing.get_context("spawn")

# (job_id, kind) -> (Process, result_path)
_active: dict[tuple[str, str], tuple[multiprocessing.process.BaseProcess, Path]] = {}
_pending: dict[tuple[str, str], threading.Event] = {}
_lock = threading.Lock()

DEFAULT_TIMEOUT_S = 180.0
# Exact surfaces retain imports/topology between frames, but still rebuild every
# mesh. The existing single-worker pool preserves cancellation and idle expiry.
_PLAYBACK = {"md_composite_trajectory_bin", "md_frames_atomistic_bin", "md_atomistic_model_bin",
             "md_frames_surface"}
_BULK = {'md_two_base_maps','md_flex_analysis','md_rmsf','md_rmsf_atomistic','md_rmsf_surface',
         'md_occupancy','md_photoproduct_likelihood','md_uv_crosslinking'}
_INTERACTIVE = {'md_frames_solvent','md_atomistic_model','md_frames_atomistic'}


def _target(
    result_path: str, module: str, qualname: str, args: tuple, timeout_s: float
) -> None:
    """Subprocess entry: own a fresh session, run the function, pickle the result.

    Self-enforces the timeout with ``SIGALRM`` so the worker dies on schedule even
    if the parent's asyncio loop is starved (e.g. another request doing synchronous
    MDAnalysis work) and never gets to kill it — the failure that let a worker run
    unbounded.  The default SIGALRM disposition terminates the process, which the
    kernel delivers regardless of what C call the worker is stuck in.
    """
    try:
        os.setsid()  # become process-group leader so the parent can killpg the tree
    except OSError:
        pass
    try:
        signal.alarm(max(1, int(timeout_s)))  # hard self-deadline, parent-independent
    except (ValueError, OSError):
        pass
    try:
        fn = getattr(importlib.import_module(module), qualname)
        # Playback uses many tiny three-column fits. A BLAS thread team per fit
        # costs more than its arithmetic and competes with the browser renderer.
        if qualname in {"md_composite_trajectory_bin", "md_frames_atomistic_bin", "md_atomistic_model_bin"}:
            from threadpoolctl import threadpool_limits

            with threadpool_limits(limits=1, user_api="blas"):
                out: tuple[str, Any] = ("ok", fn(*args))
        else:
            out = ("ok", fn(*args))
    except BaseException as exc:  # noqa: BLE001 — report any failure to the parent
        out = ("err", f"{type(exc).__name__}: {exc}")
    try:
        with open(result_path, "wb") as fh:
            pickle.dump(out, fh)
    except Exception:  # noqa: BLE001,S110 — parent treats a missing result as failure
        pass


def _kill(proc: multiprocessing.process.BaseProcess) -> None:
    """Terminate a worker and any descendants, without touching the server's group."""
    pid = proc.pid
    if pid is None:
        return
    try:
        pgid = os.getpgid(pid)
    except (ProcessLookupError, OSError):
        return
    # Only group-kill when the child made its OWN group (setsid ran) — pgid == pid.
    # Otherwise it still shares the server's group, so kill just the child.
    group = pgid == pid
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pgid, sig) if group else os.kill(pid, sig)
        except (ProcessLookupError, OSError):
            break
        proc.join(timeout=2.0)
        if not proc.is_alive():
            break


def cancel(job_id: str, kind: Optional[str] = None) -> int:
    """Kill the running analysis for ``(job_id, kind)`` — or every kind for the job
    when ``kind`` is None (view toggled off / job deselected). Returns how many were
    killed. Safe to call when nothing is running."""
    with _lock:
        waiting = [k for k in _pending if k[0] == job_id and (kind is None or k[1] == kind)]
        for key in waiting:
            _pending.pop(key).set()
        keys = [k for k in _active if k[0] == job_id and (kind is None or k[1] == kind)]
        victims = [(k, _active.pop(k)) for k in keys]
    for _key, (proc, result_path) in victims:
        _kill(proc)
        Path(result_path).unlink(missing_ok=True)
    return len(victims) + len(waiting)


async def run_analysis(
    job_id: str,
    kind: str,
    module: str,
    qualname: str,
    args: tuple,
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> Any:
    """Queue bulk analysis behind local simulations; keep playback available.

    Waiting consumes no worker and does not spend the execution timeout. Pending
    requests remain cancellable/supersedable just like running workers.
    """
    cancel(job_id,kind)
    if qualname not in _BULK | _PLAYBACK | _INTERACTIVE:
        return await _run_analysis_admitted(job_id,kind,module,qualname,args,timeout_s=timeout_s)
    from backend.core.memory_budget import analysis_activity_lease,WorkloadBusy,trajectory_activity
    from backend.core.trajectory_priority import foreground_work
    # Announce demand before admission: unattended backfill holds the same
    # activity lease and can only yield once it sees a foreground request.
    with foreground_work():
        key=(job_id,kind);cancelled=threading.Event();lease=analysis_activity_lease();acquired=False
        with _lock:_pending[key]=cancelled
        notified=False
        try:
            while qualname in _BULK:
                if cancelled.is_set():raise asyncio.CancelledError()
                try:
                    lease.__enter__();acquired=True;break
                except WorkloadBusy as exc:
                    if not notified and qualname=='md_flex_analysis':
                        path=Path(args[2]);temporary=path.with_suffix('.tmp')
                        try:
                            previous = json.loads(path.read_text())
                        except (OSError, ValueError):
                            previous = {}
                        temporary.write_text(json.dumps(dict(previous, phase=str(exc),done=0,total=0,updated_at=time.time())))
                        temporary.replace(path);notified=True
                    await asyncio.sleep(.1)
            async with trajectory_activity('bulk' if qualname in _BULK else 'playback',cancel=cancelled):
                if cancelled.is_set():raise asyncio.CancelledError()
                if qualname in _BULK:
                    from backend.core.md_playback_workers import close
                    close()
                with _lock:
                    if _pending.get(key) is cancelled:_pending.pop(key)
                return await _run_analysis_admitted(job_id,kind,module,qualname,args,timeout_s=timeout_s)
        finally:
            with _lock:
                if _pending.get(key) is cancelled:_pending.pop(key)
            if acquired:lease.__exit__(None,None,None)


async def _run_analysis_admitted(
    job_id: str, kind: str, module: str, qualname: str, args: tuple,
    *, timeout_s: float = DEFAULT_TIMEOUT_S,
) -> Any:
    """Run ``module.qualname(*args)`` in a killable subprocess and return its result.

    Supersedes any in-flight analysis for the same ``(job_id, kind)``.  Raises
    ``asyncio.CancelledError`` (propagated to the HTTP layer) if the client
    disconnects or :func:`cancel` is called, and ``TimeoutError`` past
    ``timeout_s`` — in every exit path the subprocess group is killed.
    """
    fd, result_name = tempfile.mkstemp(suffix=".pkl", prefix="md_analysis_")
    os.close(fd)
    result_path = Path(result_name)
    from backend.core import md_playback_workers

    connection = None
    successful = False
    if qualname in _PLAYBACK:
        proc, connection = md_playback_workers.acquire(_CTX)
    else:
        proc = _CTX.Process(
            target=_target,
            args=(result_name, module, qualname, args, timeout_s),
            daemon=True,
        )
        proc.start()
    with _lock:
        _active[(job_id, kind)] = (proc, result_path)

    deadline = time.monotonic() + timeout_s
    try:
        from backend.core.memory_budget import current_trajectory_activity
        activity=current_trajectory_activity()
        if activity is not None:activity.bind_child(proc.pid)
        if connection is not None:
            connection.send((result_name, module, qualname, args, timeout_s))
        while proc.is_alive() and not (connection is not None and connection.poll()):
            if time.monotonic() > deadline:
                raise TimeoutError(f"{kind} analysis exceeded {timeout_s:.0f}s")
            await asyncio.sleep(0.01 if connection is not None else 0.1)  # cancellation point — disconnect raises here
        if connection is not None and proc.is_alive():
            connection.recv()
        try:
            status, payload = pickle.loads(result_path.read_bytes())
        except (FileNotFoundError, EOFError, pickle.UnpicklingError):
            raise RuntimeError(
                f"{kind} analysis worker died without a result"
            ) from None
        if status == "err":
            raise RuntimeError(payload)
        successful = True
        return payload
    except BaseException:
        _kill(proc)
        raise
    finally:
        with _lock:
            if _active.get((job_id, kind), (None, None))[0] is proc:
                _active.pop((job_id, kind), None)
        result_path.unlink(missing_ok=True)
        if connection is not None:
            if successful:
                md_playback_workers.release(proc, connection)
            else:
                connection.close()


def active_count() -> int:
    """Number of analyses currently running (for tests / diagnostics)."""
    with _lock:
        return len(_active)
