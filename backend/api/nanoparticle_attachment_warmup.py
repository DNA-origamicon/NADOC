"""One reusable numerical worker, with revision-owned picker preparation.

Imports are amortized across edits. A picker may retain an isolated captured
revision until one matching lease consumes it; no history proof is retained.
"""
import multiprocessing
import os
from dataclasses import dataclass
from multiprocessing.shared_memory import SharedMemory
from threading import Lock, Timer
from uuid import uuid4
from weakref import ref

IDLE_SECONDS = 120.0
_lock = Lock()
_idle = None
_generation = 0


def _serve(connection, source=None, search_connections=()):
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
        os.environ[name] = '1'
    try:
        from backend.api.part_evaluation_worker import native_thread_limit, _evaluate_gold
        with native_thread_limit():
            from backend.api import part_evaluation, part_proof_commands, nanoparticle_attachment  # noqa: F401 -- warm imports
            from backend.api import routes_nanoparticles, part_np_fitting_commands, part_attachment_append, part_evaluation_append  # noqa: F401 -- warm imports
            from backend.core import atomistic, design_geometry, nanoparticle_distal_placement  # noqa: F401 -- warm imports
            from backend.core.part_np_fitting_contract import contract_defaults
            # Warm lazy command imports and existing file-digest caches only.
            # The result is discarded; each command still checks current code
            # and runtime identity and admits its own captured document.
            contract_defaults()
            from backend.api.attachment_worker_gc import allocation_scope
            connection.send('ready')
            prepared_source = prepared_cache = prepared_token = prepared_np = None
            while True:
                try:
                    message = connection.recv()
                except EOFError:
                    return
                if message[0] == 'prepare':
                    from backend.api.part_attachment_worker_preparation import read_source, prepare_source
                    _, token, name, size, nanoparticle_id = message
                    prepared_source = prepared_cache = prepared_token = prepared_np = None
                    with allocation_scope():
                        try:
                            prepared_source, records = read_source(name, size, with_geometry=True)
                            prepared_token, prepared_np = token, nanoparticle_id
                            try:
                                prepared_cache = prepare_source(prepared_source, nanoparticle_id, native_records=records)
                                detail = None if prepared_cache is not None else 'geometry_cache_unavailable'
                            except Exception as error:
                                # A disposable geometry cache is not required to
                                # execute the actual native command on this source.
                                detail = str(error)[:2048]
                            reply = ('prepared', token, prepared_cache is not None, detail,
                                     bool(prepared_cache is not None and prepared_cache.geometry_reused))
                        except Exception as error:
                            reply = ('preparation-failed', token, str(error)[:2048])
                        records = None
                    connection.send(reply)
                    continue
                lease, arguments, *prepared = message
                # Only the private supervisor-owned pipe names these buffers.
                with allocation_scope():
                    try:
                        if prepared:
                            if prepared[0] != prepared_token or prepared_source is None:
                                raise ValueError('Attachment lease has no matching prepared source')
                            _evaluate_gold(*arguments, prepared_source=prepared_source,
                                           prepared_cache=prepared_cache, prepared_np=prepared_np)
                        else:
                            _evaluate_gold(*arguments)
                    finally:
                        prepared_source = prepared_cache = prepared_token = prepared_np = None
                connection.send(('complete', lease))
    finally:
        connection.close()


@dataclass
class Prepared:
    key: tuple | None
    token: str | None
    process: object
    connection: object
    timer: object = None
    ready: bool = False
    generation: int = 0
    captured: object = None
    source: object = None
    policy_generation: int | None = None
    preparation_token: str | None = None
    preparation_buffer: object = None
    prepared: bool = False
    geometry_prepared: bool = False
    geometry_reused: bool = False
    preparation_error: str | None = None

    def release_preparation_buffer(self):
        if self.preparation_buffer is not None:
            buffer, self.preparation_buffer = self.preparation_buffer, None
            buffer.close()
            try:
                buffer.unlink()
            except FileNotFoundError:
                pass

    def accept_preparation(self, message):
        if (isinstance(message, tuple) and message[0] in {'prepared', 'preparation-failed'}
                and message[1] == self.preparation_token):
            self.prepared = message[0] == 'prepared'
            self.geometry_prepared = self.prepared and message[2]
            self.geometry_reused = bool(self.prepared and len(message) > 4 and message[4])
            self.preparation_error = message[3] if self.prepared else message[2]
            self.release_preparation_buffer()
            return True
        return False

    def clear_capture(self):
        self.release_preparation_buffer()
        self.captured = self.source = self.policy_generation = self.preparation_token = None
        self.prepared = self.geometry_prepared = self.geometry_reused = False
        self.preparation_error = None

    def close(self):
        if self.timer is not None:
            self.timer.cancel()
        self.connection.close()
        if self.process.is_alive():
            self.process.terminate()
        self.process.join(timeout=0.5)
        if self.process.is_alive():
            self.process.kill()
            self.process.join()
        self.process.close()
        self.clear_capture()


def _new_worker():
    context = multiprocessing.get_context('spawn')
    parent, child = context.Pipe()
    process = context.Process(target=_serve, args=(child,),
                              name='nadoc-attachment-worker', daemon=True)
    entry = Prepared(None, None, process, parent, generation=_generation)
    try:
        process.start()
    except BaseException:
        parent.close()
        process.close()
        raise
    finally:
        child.close()
    return entry


def _ensure_idle():
    global _idle
    if _idle is not None and not _idle.process.is_alive():
        _idle.close()
        _idle = None
    if _idle is None:
        _idle = _new_worker()
    return _idle


def prime():
    """Idempotent startup preparation; holds imports but no document state."""
    with _lock:
        _ensure_idle()


def _drain(entry):
    while entry.connection.poll():
        message = entry.connection.recv()
        if message == 'ready':
            entry.ready = True
        elif not entry.accept_preparation(message):
            raise ValueError('Unexpected idle attachment worker message')


def _matching_capture(entry, key, source, policy_generation):
    return (source is not None and entry is not None and entry.key == key and entry.captured is not None
            and entry.source is not None
            and entry.source() is source and entry.policy_generation == policy_generation
            and entry.process.is_alive())


def prepared_capture(key, *, source, policy_generation):
    """Return only a capture bound to this exact live source and host policy."""
    with _lock:
        if not _matching_capture(_idle, key, source, policy_generation):
            return None
        return _idle.captured


def _status(entry):
    pending = entry.captured is not None and not entry.prepared
    unavailable = pending and entry.preparation_error is not None
    available = entry.ready and not pending
    reason = ('imports' if not entry.ready else 'fallback' if entry.preparation_error else
              'geometry' if pending else 'ready')
    return {'status': 'unavailable' if unavailable else 'ready' if available else 'warming',
            'worker_ready': entry.ready, 'source_prepared': entry.prepared,
            'geometry_prepared': entry.geometry_prepared, 'geometry_reused': entry.geometry_reused,
            'preparation_error': entry.preparation_error, 'readiness_reason': reason}


def prepare(key, source=None, *, captured=None, expected_source=None, policy_generation=None, native_records=None):
    """Reserve imports, optionally preparing one explicitly owned source copy.

    The legacy positional source argument is ignored. Only the owned host's
    keyword capture and live-source binding select document preparation.
    """
    global _idle
    if captured is not None:
        from backend.core.models import Design
        if (type(captured) is not Design or type(expected_source) is not Design
                or captured is expected_source or captured.id != expected_source.id
                or type(policy_generation) is not int or policy_generation < 0):
            raise ValueError('Attachment preparation requires a distinct owned capture and source policy')
    with _lock:
        if _matching_capture(_idle, key, expected_source, policy_generation) and captured is not None:
            entry = _idle
        else:
            if _idle is not None and _idle.captured is not None:
                _idle.close()
                _idle = None
            entry = _ensure_idle()
            entry.key, entry.token = key, str(uuid4())
            if captured is not None:
                from backend.api.part_attachment_worker_preparation import encode_source
                from backend.core.nanoparticle_limits import GOLD_JOB_INPUT_BYTES
                payload = encode_source(captured, native_records=native_records, limit=GOLD_JOB_INPUT_BYTES)
                entry.preparation_buffer = SharedMemory(create=True, size=len(payload))
                entry.preparation_buffer.buf[:] = payload
                entry.captured, entry.source = captured, ref(expected_source)
                entry.policy_generation = policy_generation
                entry.preparation_token = str(uuid4())
                try:
                    entry.connection.send(('prepare', entry.preparation_token,
                        entry.preparation_buffer.name, len(payload), key[3]))
                except BaseException:
                    entry.close()
                    _idle = None
                    raise
        if entry.timer is not None:
            entry.timer.cancel()
        entry.timer = Timer(IDLE_SECONDS, cancel, args=(key[0], entry.token))
        entry.timer.daemon = True
        entry.timer.start()
        _drain(entry)
        return {'warmup_id': entry.token, **_status(entry)}


def status(doc, token):
    with _lock:
        entry = _idle
        if entry is None or entry.key is None or entry.key[0] != doc or entry.token != token:
            return {'status': 'absent'}
        if not entry.process.is_alive():
            return {**_status(entry), 'status': 'unavailable', 'worker_ready': False,
                    'source_prepared': False, 'geometry_prepared': False,
                    'preparation_error': 'worker_exited', 'readiness_reason': 'fallback'}
        try:
            _drain(entry)
        except (EOFError, OSError):
            return {'status': 'unavailable'}
        return _status(entry)


def cancel(doc, token):
    global _idle
    with _lock:
        if (_idle is not None and _idle.key is not None
                and _idle.key[0] == doc and _idle.token == token):
            if _idle.timer is not None:
                _idle.timer.cancel()
            if _idle.captured is not None:
                entry, _idle = _idle, None
                entry.close()
            else:
                _idle.key, _idle.token, _idle.timer = None, None, None


def claim(key):
    global _idle
    with _lock:
        if _idle is None or _idle.key != key:
            return None
        entry, _idle = _idle, None
        if entry.timer is not None:
            entry.timer.cancel()
            entry.timer = None
        if not entry.process.is_alive():
            entry.close()
            return None
        try:
            _drain(entry)
        except (EOFError, OSError):
            entry.close()
            return None
        return entry


def recycle(entry):
    """Return only a completed healthy lease, after its buffers were released."""
    global _idle
    with _lock:
        entry.clear_capture()
        entry.key, entry.token, entry.timer = None, None, None
        entry.ready = True
        if _idle is None and entry.generation == _generation and entry.process.is_alive():
            _idle = entry
        else:
            entry.close()


def shutdown():
    global _idle, _generation
    with _lock:
        _generation += 1  # an active old lease cannot recreate idle work afterward
        if _idle is not None:
            entry, _idle = _idle, None
            entry.close()
