"""Lossless transport for trusted, locally captured Corner worker inputs.

Full authoring histories remain intact. Shared-memory input is capped at 64 MiB;
both serialization and decompression have an independent 64 MiB ceiling.
This codec must never be used to accept pickles from files or HTTP clients.
"""

import pickle
import zlib

from backend.api.part_verification_worker import _BoundedInput, WorkerLimit

WIRE_LIMIT = 64 * 1024**2
EXPANDED_LIMIT = 64 * 1024**2
_MAGIC = b"NCP1"


def pack(value):
    stream = _BoundedInput(EXPANDED_LIMIT)
    pickle.dump(value, stream, protocol=pickle.HIGHEST_PROTOCOL)
    payload = _MAGIC + zlib.compress(stream.getvalue(), level=1)
    if len(payload) > WIRE_LIMIT:
        raise WorkerLimit("Corner worker compressed input budget exceeded")
    return payload


def unpack(payload):
    if len(payload) > WIRE_LIMIT:
        raise WorkerLimit("Corner worker compressed input budget exceeded")
    if bytes(payload[:len(_MAGIC)]) != _MAGIC:
        raise ValueError("Invalid Corner worker input frame")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(payload[len(_MAGIC):], EXPANDED_LIMIT + 1)
    if len(raw) > EXPANDED_LIMIT or decoder.unconsumed_tail:
        raise WorkerLimit("Corner worker expanded input budget exceeded")
    if not decoder.eof or decoder.unused_data:
        raise ValueError("Incomplete or trailing Corner worker input")
    return pickle.loads(raw)
