"""Large native worker captures retain every byte without unbounded decoding."""

import os
import pickle
import zlib

import pytest

from backend.api import corner_worker_payload as codec
from backend.api.part_verification_worker import WorkerLimit


def test_capture_larger_than_old_wire_limit_round_trips():
    shared = b"recorded history bytes\0" * 900_000
    value = {"history": shared, "same_history": shared, "selection": [1, 3, 8]}
    assert len(pickle.dumps(value)) > 16 * 1024**2
    packet = codec.pack(value)
    assert len(packet) < codec.WIRE_LIMIT
    restored = codec.unpack(memoryview(packet))
    assert restored == value
    assert restored['history'] is restored['same_history']


def test_sender_and_receiver_keep_independent_bounds(monkeypatch):
    monkeypatch.setattr(codec, 'EXPANDED_LIMIT', 1024)
    monkeypatch.setattr(codec, 'WIRE_LIMIT', 128)
    with pytest.raises(WorkerLimit):
        codec.pack(b'x' * 2048)
    with pytest.raises(WorkerLimit, match='compressed'):
        codec.pack(os.urandom(256))
    with pytest.raises(WorkerLimit, match='expanded'):
        codec.unpack(b'NCP1' + zlib.compress(b'x' * 2048))
    with pytest.raises(WorkerLimit, match='compressed'):
        codec.unpack(b'x' * 129)


@pytest.mark.parametrize('mutate', [lambda p: p[:-1], lambda p: p + b'trailing',
                                    lambda p: b'NOPE' + p[4:]])
def test_incomplete_or_trailing_frames_are_rejected(mutate):
    with pytest.raises((ValueError, zlib.error)):
        codec.unpack(mutate(codec.pack({'capture': 'intact'})))


def test_incompressible_history_between_old_and_new_wire_caps_round_trips():
    value = {"compressed_native_history": os.urandom(17 * 1024**2)}
    packet = codec.pack(value)
    assert 16 * 1024**2 < len(packet) <= codec.WIRE_LIMIT
    assert codec.unpack(packet) == value
