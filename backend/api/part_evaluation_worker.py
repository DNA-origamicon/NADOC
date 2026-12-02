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


def _evaluate_gold(input_name, input_size, output_name):
    from backend.core.nanoparticle_limits import GOLD_JOB_OUTPUT_BYTES
    run_operation(input_name, input_size, output_name, evaluate_native, GOLD_JOB_OUTPUT_BYTES)


def run_operation(input_name, input_size, output_name, evaluate, result_limit):
    """Shared bounded transport for fixed internal child entry points only.

    Neither evaluator nor output capacity comes from a document/request. The
    spawning class and its fixed target must use the same result capacity.
    """
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    output = SharedMemory(name=output_name)
    source = None
    try:
        try:
            source = SharedMemory(name=input_name)
            request = pickle.loads(source.buf[:input_size])
            result = evaluate(**request)
        except BaseException as exc:
            result = failure("evaluation_error", exc)
        encoded = _result_bytes(result, limit=result_limit)
        output.buf[RESULT_HEADER_BYTES:RESULT_HEADER_BYTES + len(encoded)] = encoded
        struct.pack_into("!I", output.buf, 0, len(encoded))
    finally:
        if source is not None:
            source.close()
        output.close()


class EvaluationWorker(VerificationWorker):
    def __init__(self, design, operation):
        # A strict JSON request cannot supply Python objects to the trusted
        # internal pickle transport. Its combined size is bounded before spawn.
        validate_operation_input(operation)
        operation = json.loads(json.dumps(operation, allow_nan=False))
        from backend.core.nanoparticle_limits import is_gold_fitting_job, GOLD_JOB_INPUT_BYTES, GOLD_JOB_OUTPUT_BYTES
        if is_gold_fitting_job(operation):
            stream = _BoundedInput(GOLD_JOB_INPUT_BYTES)
            pickle.dump({"source": design, "operation": operation}, stream, protocol=pickle.HIGHEST_PROTOCOL)
            self._initialize_input((stream.getvalue(),), _target=_evaluate_gold,
                _result_limit=GOLD_JOB_OUTPUT_BYTES, _name="nadoc-gold-fitting")
            return
        super().__init__({"source": design, "operation": operation},
                         _target=_evaluate, _result_limit=MAX_CANDIDATE_BYTES,
                         _name="nadoc-part-evaluation")

    def result(self):
        result = self._read_result()
        if result.get("status") not in {
            "ready", "preview", "verified", "reproduced_import", "failed", "mismatch", "unverified",
        }:
            raise ValueError("Invalid part evaluation result")
        if result["status"] == "ready" and not isinstance(result.get("candidate"), dict):
            raise ValueError("Part evaluation candidate is missing")
        return result
