"""Bounded process transport for explicitly requested expensive recipe work.

The supervisor owns deadlines and publication. The child sees only a captured
authoring recipe and a server-validated operation, never a live document session.
"""

import json
import os
import pickle
import struct
from contextlib import contextmanager
from importlib import import_module
from multiprocessing.shared_memory import SharedMemory
from multiprocessing.connection import wait as wait_connections
from time import monotonic
from uuid import uuid4

from backend.api.part_verification_worker import (
    RESULT_HEADER_BYTES, VerificationWorker, _BoundedInput, _result_bytes, failure,
)
from backend.core.part_operation_input import validate_operation_input


MAX_CANDIDATE_BYTES = 16_000_000


@contextmanager
def native_thread_limit():
    """One numerical-thread policy for private native worker operations."""
    # Spawn entry points can import pools before the target's environment policy.
    # Limit already loaded pools for this evaluation and restore them on return.
    for module in ("numpy", "scipy.linalg", "scipy.optimize", "scipy.spatial.transform",
                   "scipy.spatial.distance", "scipy.interpolate"):
        import_module(module)
    from threadpoolctl import threadpool_limits

    with threadpool_limits(limits=1):
        yield


def evaluate_native(source, operation):
    """Use the same numerical runtime policy for either private input transport."""
    with native_thread_limit():
        from backend.api.part_evaluation import evaluate

        return evaluate(source, operation)


def _evaluate(input_name, input_size, output_name):
    run_operation(input_name, input_size, output_name, evaluate_native, MAX_CANDIDATE_BYTES)


def _evaluate_gold(input_name, input_size, output_name, *, prepared_source=None,
                   prepared_cache=None, prepared_np=None):
    from backend.core.nanoparticle_limits import GOLD_JOB_OUTPUT_BYTES
    run_operation(input_name, input_size, output_name, evaluate_native, GOLD_JOB_OUTPUT_BYTES,
                  native_attachment=True, prepared_source=prepared_source,
                  prepared_cache=prepared_cache, prepared_np=prepared_np)


def run_operation(input_name, input_size, output_name, evaluate, result_limit, *, native_attachment=False,
                  prepared_source=None, prepared_cache=None, prepared_np=None):
    """Shared bounded transport for fixed internal child entry points only.

    Neither evaluator nor output capacity comes from a document/request. The
    spawning class and its fixed target must use the same result capacity.
    """
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    output = SharedMemory(name=output_name)
    source = None
    native = False
    try:
        try:
            source = SharedMemory(name=input_name)
            request = pickle.loads(source.buf[:input_size])
            from backend.api.part_attachment_transport import native_output, requested
            native = native_attachment and requested(request['operation'])
            from backend.api.part_attachment_worker_preparation import prepared_context
            if prepared_source is not None:
                operation = request['operation']
                if (request.get('source') is not None or not native
                        or operation['request']['params'].get('nanoparticle_id') != prepared_np
                        or operation['header'].get('source_design_id') != prepared_source.id):
                    raise ValueError('Attachment operation differs from its prepared source')
                request['source'] = prepared_source
            from backend.api.attachment_worker_gc import allocation_scope
            with allocation_scope(enabled=native):
                try:
                    with native_output(native), prepared_context(prepared_cache, prepared_source, prepared_np):
                        result = evaluate(**request)
                except BaseException as exc:
                    result = failure("evaluation_error", exc)
                if native:
                    from backend.api.part_attachment_transport import encode_result
                    encoded = encode_result(result, limit=result_limit, encode_json=_result_bytes)
                else:
                    encoded = _result_bytes(result, limit=result_limit)
                output.buf[RESULT_HEADER_BYTES:RESULT_HEADER_BYTES + len(encoded)] = encoded
                struct.pack_into("!I", output.buf, 0, len(encoded))
                del result, request, encoded
        except BaseException as exc:
            encoded = _result_bytes(failure("evaluation_error", exc), limit=result_limit)
            output.buf[RESULT_HEADER_BYTES:RESULT_HEADER_BYTES + len(encoded)] = encoded
            struct.pack_into("!I", output.buf, 0, len(encoded))
    finally:
        if source is not None:
            source.close()
        output.close()


class EvaluationWorker(VerificationWorker):
    def __init__(self, design, operation, *, attachment_key=None):
        # A strict JSON request cannot supply Python objects to the trusted
        # internal pickle transport. Its combined size is bounded before spawn.
        validate_operation_input(operation)
        operation = json.loads(json.dumps(operation, allow_nan=False))
        from backend.api.part_attachment_transport import requested
        self._native_attachment = requested(operation)
        self._candidate_design_id = design.id
        self._candidate_feature_id = operation['header'].get('identity')
        from backend.core.nanoparticle_limits import is_gold_fitting_job, GOLD_JOB_INPUT_BYTES, GOLD_JOB_OUTPUT_BYTES
        if is_gold_fitting_job(operation):
            prepared = None
            if attachment_key is not None:
                from backend.api.nanoparticle_attachment_warmup import claim
                prepared = claim(attachment_key)
            reuse_source = (prepared is not None and self._native_attachment
                            and prepared.captured is design and prepared.preparation_token is not None
                            and operation['header'].get('source_revision') == prepared.key[2]
                            and operation['request'].get('expected_revision') == prepared.key[2]
                            and operation['request']['params'].get('nanoparticle_id') == prepared.key[3]
                            and not (prepared.preparation_error and not prepared.prepared))
            try:
                stream = _BoundedInput(GOLD_JOB_INPUT_BYTES)
                pickle.dump({'source': None if reuse_source else design, 'operation': operation},
                            stream, protocol=pickle.HIGHEST_PROTOCOL)
                self._initialize_input((stream.getvalue(),), _target=_evaluate_gold,
                    _result_limit=GOLD_JOB_OUTPUT_BYTES, _name='nadoc-gold-fitting')
                if prepared is not None:
                    self._process.close()  # unstarted fallback; buffers remain owned here
                    self._process = prepared.process
                    self._warm_connection = prepared.connection
                    self._warm_prepared = prepared
                    self._lease_token = str(uuid4())
                    self._lease_complete = False
                    self._lease_reusable = False
                    self._preparation_token = prepared.preparation_token if reuse_source else None
            except BaseException:
                if prepared is not None:
                    prepared.close()
                raise
            return
        super().__init__({"source": design, "operation": operation},
                         _target=_evaluate, _result_limit=MAX_CANDIDATE_BYTES,
                         _name="nadoc-part-evaluation")

    def start(self):
        connection = getattr(self, '_warm_connection', None)
        if connection is None:
            return super().start()
        message = (self._lease_token, (self._input.name, self._input.size, self._output.name))
        if self._preparation_token is not None:
            message = (*message, self._preparation_token)
        connection.send(message)

    def wait(self, timeout):
        connection = getattr(self, '_warm_connection', None)
        if connection is None:
            return super().wait(timeout)
        deadline = monotonic() + max(0, timeout)
        while not self._lease_complete:
            available = wait_connections([connection, self._process.sentinel],
                                         max(0, deadline - monotonic()))
            if connection in available:
                try:
                    message = connection.recv()
                except (EOFError, OSError):
                    return True  # result() reports an exited/broken worker.
                if message == ('complete', self._lease_token):
                    self._lease_complete = True
                    return True
                if message != 'ready' and not self._warm_prepared.accept_preparation(message):
                    raise ValueError('Attachment worker returned a different lease')
            if self._process.sentinel in available:
                return True
            if monotonic() >= deadline:
                return False
        return True

    def _read_result(self):
        warm = getattr(self, '_warm_connection', None) is not None
        if not warm and not self._native_attachment:
            return super()._read_result()
        if warm and not self._lease_complete:
            if not self._process.is_alive():
                return failure('worker_exited')
            raise ValueError('Attachment worker has not completed its lease')
        if not warm:
            if self._process.is_alive():
                raise ValueError('Attachment worker has not exited')
            if self._process.exitcode != 0:
                return failure('worker_exited')
        size = struct.unpack_from('!I', self._output.buf)[0]
        if not 0 < size <= self._result_limit:
            raise ValueError('Invalid attachment worker result size')
        from backend.api.part_attachment_transport import decode_result
        result = decode_result(bytes(self._output.buf[RESULT_HEADER_BYTES:RESULT_HEADER_BYTES + size]),
                               allow_native=self._native_attachment)
        if not isinstance(result, dict) or not isinstance(result.get('issues'), list):
            raise ValueError('Invalid attachment worker result')
        return result

    def close(self):
        if self._closed:
            return
        prepared = getattr(self, '_warm_prepared', None)
        if prepared is not None and self._lease_complete and self._lease_reusable and self._process.is_alive():
            try:
                self._release_buffers()
            except BaseException:
                # A transport cleanup failure must not return this process to
                # the idle manager while its previous lease is unresolved.
                prepared.close()
                self._process_closed = True
                raise
            from backend.api.nanoparticle_attachment_warmup import recycle
            self._process_closed = True
            self._closed = True
            recycle(prepared)
            return
        try:
            super().close()
        finally:
            connection = getattr(self, '_warm_connection', None)
            if connection is not None:
                connection.close()
            if prepared is not None:
                prepared.clear_capture()

    def result(self):
        result = self._read_result()
        if result.get("status") not in {
            "ready", "preview", "verified", "reproduced_import", "failed", "mismatch", "unverified",
        }:
            raise ValueError("Invalid part evaluation result")
        if result['status'] == 'ready':
            if self._native_attachment:
                from backend.core.models import Design
                candidate = result.get('candidate')
                if (type(candidate) is not Design or candidate.id != self._candidate_design_id
                        or not candidate.feature_log
                        or candidate.feature_log[-1].id != self._candidate_feature_id
                        or candidate.feature_log[-1].op_kind != 'nanoparticle-attach-overhang'):
                    raise ValueError('Native attachment candidate differs from its owned operation')
            elif not isinstance(result.get('candidate'), dict):
                raise ValueError('Part evaluation candidate is missing')
        if getattr(self, '_warm_connection', None) is not None:
            # Failed/cancelled/stale leases are never recycled. The supervisor
            # calls result only after its source/revision/cancellation checks.
            self._lease_reusable = result['status'] == 'ready'
        return result
