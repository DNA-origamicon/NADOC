"""Completion-ordered, bounded tile concurrency inside the cancellable map process.

Threads share read-only multipole coefficients. No child processes survive a
cancel, and at most `workers` tiles (including the yielded tile) are retained.
"""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED


def bounded_tiles(function, items, workers=1):
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError('EM tile workers must be an integer from 1 to 4')
    if workers == 1:
        yield from map(function, items)
        return
    source = iter(items)
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix='em-tile') as pool:
        pending = set()
        try:
            for _ in range(workers):
                item = next(source, None)
                if item is None:
                    break
                pending.add(pool.submit(function, item))
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                future = next(iter(done))
                pending.remove(future)
                yield future.result()
                item = next(source, None)
                if item is not None:
                    pending.add(pool.submit(function, item))
        finally:
            for future in pending:
                future.cancel()
