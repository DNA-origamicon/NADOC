"""Private target-independent source preparation inside an attachment worker."""
from contextlib import nullcontext
from multiprocessing.shared_memory import SharedMemory
import pickle

from backend.core.models import Design


def read_source(name, size):
    buffer = SharedMemory(name=name)
    try:
        if not 0 < size <= buffer.size:
            raise ValueError('Invalid attachment preparation source size')
        source = pickle.loads(buffer.buf[:size])
    finally:
        buffer.close()
    if type(source) is not Design:
        raise ValueError('Attachment preparation requires an isolated Design')
    return source


def prepare_source(source, nanoparticle_id):
    from backend.core.nanoparticle_attachment_preparation import prepare_attachment
    return prepare_attachment(source, nanoparticle_id)


def prepared_context(prepared, source, nanoparticle_id):
    if prepared is None:
        return nullcontext()
    from backend.core.nanoparticle_attachment_preparation import use_attachment_preparation
    return use_attachment_preparation(prepared, source, nanoparticle_id)
