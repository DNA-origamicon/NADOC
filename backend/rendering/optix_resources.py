"""Explicit native CPU budget; preserve the desktop default unless configured."""
import os


def render_threads():
    value = os.environ.get('NADOC_OPTIX_THREADS', '2')
    try:
        count = int(value)
    except ValueError:
        raise ValueError('NADOC_OPTIX_THREADS must be an integer from 1 to 64') from None
    if not 1 <= count <= 64:
        raise ValueError('NADOC_OPTIX_THREADS must be an integer from 1 to 64')
    return count
