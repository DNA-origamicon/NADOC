"""Private target-independent source preparation inside an attachment worker."""
from contextlib import nullcontext
from multiprocessing.shared_memory import SharedMemory
import pickle

from backend.core.models import Design
from backend.api.part_verification_worker import _BoundedInput, WorkerLimit


class _GeometryInput(_BoundedInput):
    def write(self, data):
        # Protocol 5 emits NumPy storage as PickleBuffer. Its raw view is a
        # contiguous byte view, so the existing limit counts bytes exactly.
        return super().write(data.raw() if isinstance(data, pickle.PickleBuffer) else data)


def encode_source(source, *, native_records=None, limit=None):
    stream = _GeometryInput(limit)
    try:
        pickle.dump(source_packet(source, native_records), stream, protocol=pickle.HIGHEST_PROTOCOL)
    except WorkerLimit:
        if native_records is None:
            raise
        # An optional display capture must never make an otherwise admissible
        # source exceed the transport budget. Use the established native rebuild.
        stream = _GeometryInput(limit)
        pickle.dump(source, stream, protocol=pickle.HIGHEST_PROTOCOL)
    return stream.getvalue()


def read_source(name, size, *, with_geometry=False):
    buffer = SharedMemory(name=name)
    try:
        if not 0 < size <= buffer.size:
            raise ValueError('Invalid attachment preparation source size')
        source = pickle.loads(buffer.buf[:size])
    finally:
        buffer.close()
    records = None
    if type(source) is dict and source.get('format') == 'attachment-source-v1':
        packet, source = source, source['source']
        try:
            from backend.api.attachment_geometry_transfer import unpack
            records = unpack(packet['geometry'])
        except (ValueError, TypeError, KeyError, AttributeError, MemoryError):
            pass  # Optional geometry transfer failed; rebuild from the source.
    if type(source) is not Design:
        raise ValueError('Attachment preparation requires an isolated Design')
    return (source, records) if with_geometry else source


def source_packet(source, native_records=None):
    if native_records is not None:
        try:
            from backend.api.attachment_geometry_transfer import pack
            return {'format': 'attachment-source-v1', 'source': source, 'geometry': pack(native_records)}
        except (ValueError, TypeError, MemoryError):
            pass
    return source


def prepare_source(source, nanoparticle_id, *, native_records=None):
    from backend.core.nanoparticle_attachment_preparation import prepare_attachment
    return prepare_attachment(source, nanoparticle_id, native_records=native_records)


def prepared_context(prepared, source, nanoparticle_id):
    if prepared is None:
        return nullcontext()
    from backend.core.nanoparticle_attachment_preparation import use_attachment_preparation
    return use_attachment_preparation(prepared, source, nanoparticle_id)
