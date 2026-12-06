"""Parallel tile work must remain ordered, bounded and contained in its worker."""
from threading import Lock, current_thread, enumerate as threads
import time

import pytest

from backend.physics.em_tile_pipeline import bounded_tiles


def test_parallel_tiles_do_not_wait_for_slow_first_tile_and_remain_bounded():
    consumed = completed = active = maximum = 0
    lock = Lock()
    def source():
        nonlocal consumed
        for i in range(15):
            consumed += 1
            assert consumed - completed <= 4
            yield i
    def work(i):
        nonlocal active, maximum
        with lock:
            active += 1
            maximum = max(maximum, active)
        time.sleep(.04 if i == 0 else .005)
        with lock:
            active -= 1
        return i*i
    outputs = []
    for value in bounded_tiles(work, source(), 4):
        outputs.append(value)
        completed += 1
    assert sorted(outputs) == [i*i for i in range(15)]
    assert outputs[0] != 0
    assert 1 < maximum <= 4
    assert not any(thread.name.startswith('em-tile') for thread in threads())


def test_failure_is_propagated_and_no_threads_survive():
    def work(i):
        if i == 1:
            raise ValueError('field failed')
        time.sleep(.01)
        return i
    with pytest.raises(ValueError, match='field failed'):
        list(bounded_tiles(work, range(20), 4))
    assert not any(thread.name.startswith('em-tile') for thread in threads())
    main = current_thread().ident
    assert list(bounded_tiles(lambda i: (i, current_thread().ident), range(2))) == [(0, main), (1, main)]
    for invalid in (0, 5, True, 1.5):
        with pytest.raises(ValueError):
            list(bounded_tiles(str, range(1), invalid))
