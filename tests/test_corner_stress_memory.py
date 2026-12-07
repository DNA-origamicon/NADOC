from scripts.corner_stress_memory import GIB, admit, reservation


def test_future_peaks_reserved_even_before_workers_allocate():
    assert not admit(20*GIB, GIB, 20*GIB, 1.5*GIB, 0)
    assert admit(20*GIB, GIB, 10*GIB, 1.5*GIB, 0)


def test_pressure_headroom_and_backstop_pause_then_recover():
    assert not admit(3*GIB, 12*GIB, 12*GIB, GIB, 0)
    assert not admit(12*GIB, 12*GIB, 12*GIB, GIB, 1)
    assert not admit(12*GIB, 22*GIB, 12*GIB, GIB, 0)
    assert admit(12*GIB, 12*GIB, 12*GIB, GIB, 0)


def test_large_cases_limit_burst_but_small_allow_sixteen():
    assert not admit(30*GIB, 0, 14*reservation({'size':24}), reservation({'size':24}), 0)
    assert admit(30*GIB, 0, 15*reservation({'size':6}), reservation({'size':6}), 0)
