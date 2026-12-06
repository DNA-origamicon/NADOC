"""Delta-only detached SSH owner, reusing Alpine's private socket transport."""
import asyncio
import hashlib
import os
from pathlib import Path
import sys

from backend.core.alpine_worker import ROOT, Worker, WorkerClient


def runtime_dir():
    suffix = hashlib.sha256(str(ROOT).encode()).hexdigest()[:12]
    directory = Path('/tmp') / f'nadoc-delta-worker-{os.getuid()}-{suffix}'
    directory.mkdir(mode=0o700, exist_ok=True)
    stat = directory.lstat()
    if directory.is_symlink() or stat.st_uid != os.getuid() or stat.st_mode & 0o077:
        raise PermissionError('Delta worker directory must be private to this user')
    return directory


class DeltaWorkerClient(WorkerClient):
    worker_module = 'backend.core.delta_worker'
    detached_transfers = False  # Existing authenticated workers provide byte transfers; API owns orchestration.

    def __init__(self, directory=None):
        super().__init__(directory or runtime_dir())


class DeltaWorker(Worker):
    async def dispatch(self, method, args):
        if method not in {'ping', 'connect', 'disconnect', 'run', 'mkdir_p', 'sftp_put', 'sftp_get'}:
            raise ValueError('Unsupported Delta worker operation')
        return await super().dispatch(method, args)


if __name__ == '__main__':
    from backend.core.delta_connection import DeltaSession
    os.umask(0o077)
    asyncio.run(DeltaWorker(Path(sys.argv[1]), DeltaSession()).serve())
