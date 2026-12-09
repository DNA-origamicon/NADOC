"""Small disposable exact-input caches for topology checks during native replay."""
from collections import OrderedDict
from threading import RLock

_lock = RLock()
_entries = OrderedDict()


def clear():
    with _lock:
        _entries.clear()


def cached(namespace, key, build):
    identity = namespace, key
    with _lock:
        if identity in _entries:
            _entries.move_to_end(identity)
            return _entries[identity]
    result = build()  # Never retain a failed validation/computation.
    with _lock:
        _entries[identity] = result
        _entries.move_to_end(identity)
        while len(_entries) > 32:
            _entries.popitem(last=False)
    return result
