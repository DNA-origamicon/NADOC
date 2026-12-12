"""Parent-owned spawned numerical helpers; no nested or orphan worker pool."""
import multiprocessing
import os


def _serve(connection):
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[name] = '1'
    try:
        from backend.api.part_evaluation_worker import native_thread_limit
        with native_thread_limit():
            from backend.core.nanoparticle_distal_placement import solve_distal_chunk
            connection.send('ready')
            while True:
                try:
                    arguments = connection.recv()
                except EOFError:
                    return
                try:
                    connection.send((True, solve_distal_chunk(*arguments)))
                except Exception:
                    connection.send((False, None))
    finally:
        connection.close()


class SearchWorkers:
    def __init__(self, count=None):
        self.processes, self.connections = [], []
        # A scheduling choice, never a design admission limit. Failure uses the
        # same serial solver. Every process keeps native numerical threads at one.
        count = min(4, os.cpu_count() or 1) if count is None else count
        context = multiprocessing.get_context('spawn')
        try:
            for _ in range(count):
                parent, child = context.Pipe()
                process = context.Process(target=_serve, args=(child,), daemon=True,
                                          name='nadoc-attachment-search')
                try:
                    process.start()
                except BaseException:
                    parent.close()
                    process.close()
                    raise
                finally:
                    child.close()
                self.processes.append(process)
                self.connections.append(parent)
        except Exception:
            self.close()

    def close(self):
        for connection in self.connections:
            connection.close()
        for process in self.processes:
            if process.is_alive():
                process.terminate()
        for process in self.processes:
            process.join(timeout=0.5)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()
        self.processes.clear()
        self.connections.clear()
