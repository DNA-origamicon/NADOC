"""Optional owned transport for independent distal starts, in seed order.

Only a spawned attachment host installs these private connections. Ordinary
replay remains serial, with identical inputs, all seeds and acceptance checks.
"""
_connections = ()


def configure(connections):
    global _connections
    _connections = tuple(connections)


def proposals(problem, starts):
    if not _connections:
        return None
    count = len(_connections)
    try:
        for i, connection in enumerate(_connections):
            indices = list(range(i * starts // count, (i + 1) * starts // count))
            connection.send((*problem, starts, indices))
        results = []
        for connection in _connections:
            ok, chunk = connection.recv()
            if not ok:
                raise RuntimeError('Optional fitting worker failed')
            results.extend(chunk)
        return results
    except (OSError, EOFError, RuntimeError):
        configure(())
        return None  # The ordinary solver remains available after resource failure.
