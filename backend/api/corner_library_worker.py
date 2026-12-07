"""Cancellable compact preview/validation with two immutable geometry checkpoints."""
import os
import pickle
import struct
from multiprocessing.shared_memory import SharedMemory
from time import monotonic
import orjson
from backend.api.part_verification_worker import VerificationWorker, _BoundedInput

_RESULT = 1024**2
_FRAME = 32 * 1024**2
_OFFSETS = (_RESULT + 4, _RESULT + 8 + _FRAME)


def unavailable(reason='Preview validation unavailable.'):
    from backend.api.corner_score_worker import unavailable as old_unavailable
    return {**old_unavailable(), 'geometry': reason + ' Apply can use the normal solver.',
            'geometry_pending': False, 'geometry_valid': None}


def _run(input_name, input_size, output_name):
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[name] = '1'
    os.environ['NADOC_CORNER_WORKER'] = '1'
    source, output = SharedMemory(name=input_name), SharedMemory(name=output_name)
    frames = 0
    def emit(event):
        nonlocal frames
        data = orjson.dumps(event, option=orjson.OPT_SERIALIZE_NUMPY)
        if len(data) > _FRAME or frames >= len(_OFFSETS):
            raise ValueError('Corner preview geometry transport budget exceeded')
        offset = _OFFSETS[frames]
        output.buf[offset+4:offset+4+len(data)] = data
        # Single writer publishes size only after the immutable payload is ready.
        struct.pack_into('!I', output.buf, offset, len(data)); frames += 1
    try:
        try:
            from backend.api.corner_library_preview import run
            from backend.library.corner_validated_result import publish
            design, angle, allow_repair = pickle.loads(source.buf[:input_size])
            handoff = {}
            def validated(model, verdict, provenance):
                try:
                    handoff.update(publish(design, model, verdict, provenance))
                except Exception as error:
                    # A disposable cache failure never invalidates a passed audit.
                    handoff['error'] = str(error)[:300]
            result = run(design, angle, emit, on_validated=validated, allow_repair=allow_repair)
            result['handoff'] = handoff
        except Exception as error:
            result = dict(status='failed', issues=[{'detail': str(error)[:1000]}],
                          score=unavailable(str(error)[:300]))
        data = orjson.dumps(result, option=orjson.OPT_SERIALIZE_NUMPY)
        if len(data) > _RESULT:
            data = orjson.dumps(dict(status='failed', issues=[], score=unavailable('Validation report exceeds budget.')))
        output.buf[4:4+len(data)] = data
        struct.pack_into('!I', output.buf, 0, len(data))
    finally:
        source.close(); output.close()


class CornerLibraryWorker(VerificationWorker):
    def __init__(self, design, angle, *, allow_repair=True):
        stream = _BoundedInput(16 * 1024**2)
        pickle.dump((design, angle, allow_repair), stream, protocol=pickle.HIGHEST_PROTOCOL)
        self._initialize_input((stream.getvalue(),), _target=_run,
            _result_limit=_RESULT + 2 * (_FRAME + 4), _name='nadoc-corner-library')
        self._next_frame = 0

    def drain(self, emit):
        while self._next_frame < len(_OFFSETS):
            offset = _OFFSETS[self._next_frame]
            size = struct.unpack_from('!I', self._output.buf, offset)[0]
            if not size:
                break
            if size > _FRAME:
                raise ValueError('Invalid Corner preview checkpoint')
            emit(orjson.loads(bytes(self._output.buf[offset+4:offset+4+size])))
            self._next_frame += 1


def evaluate(design, angle, check_cancel, emit, *, timeout=60, allow_repair=True):
    worker = CornerLibraryWorker(design, angle, allow_repair=allow_repair)
    started = monotonic()
    try:
        worker.start()
        while True:
            done = worker.wait(.025)
            check_cancel()
            worker.drain(emit)
            if done:
                result = worker.result()
                result.setdefault('timings', {})['worker_wall_ms'] = 1000 * (monotonic() - started)
                return result
            if monotonic() - started >= timeout:
                return dict(status='failed', issues=[], score=unavailable('Preview validation timed out.'))
    finally:
        worker.close()
