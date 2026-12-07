"""Admission must reserve startup peaks, not just currently resident memory."""
from scripts.run_hc_join_panel_adaptive import GIB, admission


def test_starting_workers_reserve_their_future_memory():
    allowed, reasons, future = admission(10*GIB, GIB, [0]*6, GIB, 0)
    assert future == 6*GIB
    assert not allowed
    assert 'host-reserve' in reasons


def test_resident_peaks_are_not_counted_twice():
    allowed, reasons, future = admission(6*GIB, 15*GIB, [GIB]*15, GIB, 0)
    assert allowed and not reasons and future == 0


def test_large_worker_cannot_subsidize_smaller_starting_workers():
    allowed, _, future = admission(6*GIB, 3*GIB, [3*GIB, 0, 0], GIB, 0)
    assert future == 2*GIB
    assert not allowed


def test_pressure_and_scope_pause_admission():
    assert not admission(20*GIB, GIB, [], GIB, 1)[0]
    assert not admission(20*GIB, 22*GIB, [], GIB, 0)[0]
    assert admission(20*GIB, GIB, [], GIB, .99)[0]
