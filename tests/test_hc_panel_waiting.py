"""Batch waiting must acquire the original reservation, never suppress errors."""
from types import SimpleNamespace
import pytest
from scripts.hc_join_panel_waiting_worker import MemoryBudgetExceeded, enter_when_available

CAPACITY = ('Atomistic model construction requires 1567 MiB of additional RAM; '
            '887 MiB remains after active reservations and system reserve.')


def test_wait_then_acquire_original_guard():
    reservation = SimpleNamespace(label='Atomistic model construction', amount=100)
    calls = []
    waits = []
    clock = [0]
    def enter(value):
        calls.append(value)
        if len(calls) == 1:
            raise MemoryBudgetExceeded(CAPACITY)
        return value
    def sleep(seconds):
        clock[0] += seconds
    assert enter_when_available(reservation, enter, waits, sleep=sleep,
                                now=lambda: clock[0]) is reservation
    assert calls == [reservation, reservation]
    assert waits[0]['waited_seconds'] == 1


def test_malformed_registry_still_fails_immediately():
    reservation = SimpleNamespace(label='Atomistic model construction', amount=100)
    def enter(_):
        raise MemoryBudgetExceeded('Invalid existing memory reservation')
    with pytest.raises(MemoryBudgetExceeded, match='Invalid existing'):
        enter_when_available(reservation, enter, [], sleep=lambda _: pytest.fail('Must not wait'))


def test_capacity_timeout_is_not_suppressed():
    reservation = SimpleNamespace(label='Atomistic model construction', amount=100)
    def enter(_):
        raise MemoryBudgetExceeded(CAPACITY)
    with pytest.raises(MemoryBudgetExceeded):
        enter_when_available(reservation, enter, [], timeout=0)
