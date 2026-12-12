"""Private native-object results for the host-owned live attachment operation.

The source already crosses private process transport as an isolated native
Design. Returning the resulting Design avoids a lossy JSON roundtrip and its
schema/parity rescans. No request, document or public response accepts pickle.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from io import BytesIO
import json
import pickle
import struct

from backend.api.part_verification_worker import _BoundedInput, WorkerLimit, failure
from backend.core.models import Design


MARKER = 'native_attachment_v1'
_MAGIC = b'NPA1'
_native_output = ContextVar('attachment_native_output', default=False)


def requested(operation):
    """A fixed private host header selects this transport, never request data."""
    header, request = operation['header'], operation['request']
    if 'attachment_native_result_version' not in header:
        return False
    if (type(header['attachment_native_result_version']) is not int
            or header['attachment_native_result_version'] != 1
            or type(header.get('attachment_recording_version')) is not int
            or header['attachment_recording_version'] != 1
            or request.get('operation') != 'append'
            or request.get('kind') != 'nanoparticle-attach-overhang'):
        raise ValueError('Native result transport requires the owned live attachment operation')
    return True


@contextmanager
def native_output(enabled):
    token = _native_output.set(enabled)
    try:
        yield
    finally:
        _native_output.reset(token)


def candidate_output(candidate, operation):
    if _native_output.get() and requested(operation):
        if type(candidate) is not Design:
            raise ValueError('Native attachment did not return a Design')
        return candidate
    return candidate.model_dump(mode='json')


def encode_result(result, *, limit, encode_json):
    """Encode only internally produced native candidates into a bounded frame."""
    candidate = result.get('candidate')
    if type(candidate) is not Design:
        return encode_json(result, limit=limit)
    if result.get('status') != 'ready':
        raise ValueError('Only completed attachment results carry a native candidate')
    metadata = {key: value for key, value in result.items() if key != 'candidate'}
    metadata['candidate_transport'] = MARKER
    encoded = encode_json(metadata, limit=limit)
    if json.loads(encoded).get('status') != 'ready':
        return encoded  # The bounded JSON encoder returned its limit refusal.
    stream = _BoundedInput(limit)
    try:
        stream.write(_MAGIC + struct.pack('!I', len(encoded)))
        stream.write(encoded)
        pickle.dump(candidate, stream, protocol=pickle.HIGHEST_PROTOCOL)
    except WorkerLimit:
        return encode_json(failure('result_limit'), limit=limit)
    return stream.getvalue()


def decode_result(payload, *, allow_native):
    """Read a native frame only for the matching supervisor-owned worker lease."""
    if not payload.startswith(_MAGIC):
        return json.loads(payload)
    if not allow_native:
        raise ValueError('Unexpected native attachment result')
    if len(payload) < 8:
        raise ValueError('Truncated native attachment result')
    size = struct.unpack_from('!I', payload, 4)[0]
    end = 8 + size
    if not 0 < size or end >= len(payload):
        raise ValueError('Invalid native attachment metadata size')
    metadata = json.loads(payload[8:end])
    if (type(metadata) is not dict or metadata.get('status') != 'ready'
            or metadata.get('candidate_transport') != MARKER
            or type(metadata.get('issues')) is not list or 'candidate' in metadata):
        raise ValueError('Invalid native attachment metadata')
    # Both bytes and class authority come exclusively from our installed child
    # process and parent-owned shared memory, never external serialized data.
    stream = BytesIO(payload[end:])
    candidate = pickle.Unpickler(stream).load()
    if type(candidate) is not Design or stream.read(1):
        raise ValueError('Invalid native attachment candidate')
    return {**metadata, 'candidate': candidate}
