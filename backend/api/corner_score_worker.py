"""Cancellation-safe isolation for lookup advice; never publishes a structure."""

import os
import pickle
import struct
from multiprocessing.shared_memory import SharedMemory
from time import monotonic

from backend.api.part_verification_worker import (
    VerificationWorker,
    _BoundedInput,
    _result_bytes,
)


def _run(input_name, input_size, output_name):
    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[name] = "1"
    os.environ["NADOC_CORNER_WORKER"] = "1"
    if hasattr(os, "nice"):
        os.nice(5)
    source, output = SharedMemory(name=input_name), SharedMemory(name=output_name)
    try:
        try:
            from backend.api.corner_score import assess

            result = {
                "status": "verified",
                "issues": [],
                "score": assess(pickle.loads(source.buf[:input_size])),
            }
        except Exception:
            result = {"status": "failed", "issues": [], "score": unavailable()}
        encoded = _result_bytes(result, limit=16384)
        output.buf[4 : 4 + len(encoded)] = encoded
        struct.pack_into("!I", output.buf, 0, len(encoded))
    finally:
        source.close()
        output.close()


def unavailable():
    return {
        "value": None,
        "coverage": "Lookup assessment unavailable. Apply can still use the normal search.",
        "routing": "Passed native preview routing checks.",
        "motif": "Not assessed.",
        "geometry": "Pending — full geometry validation starts after Apply.",
        "geometry_pending": True,
    }


class CornerScoreWorker(VerificationWorker):
    def __init__(self, design):
        stream = _BoundedInput(16 * 1024**2)
        pickle.dump(design, stream, protocol=pickle.HIGHEST_PROTOCOL)
        self._initialize_input(
            (stream.getvalue(),),
            _target=_run,
            _result_limit=16384,
            _name="nadoc-corner-score",
        )


def evaluate(design, check_cancel):
    worker = CornerScoreWorker(design)
    try:
        worker.start()
        deadline = monotonic() + 30
        while not worker.wait(0.1):
            check_cancel()
            if monotonic() >= deadline:
                return unavailable()
        check_cancel()
        return worker.result().get("score", unavailable())
    finally:
        worker.close()
