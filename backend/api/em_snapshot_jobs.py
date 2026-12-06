"""Disk-backed, cancellable single-map jobs with real worker progress and tile reads."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import shutil
import signal
import tempfile
import time
import uuid

from fastapi import HTTPException, Query
from starlette.responses import FileResponse, Response
import orjson
import numpy as np

from backend.physics.em_volume_archive import read_frame
from backend.rendering.em_interpolation import encode_display_result


def mount_snapshot_routes(router, request_model, solver_python, root, lock):
    class MapRequest(request_model):
        prepare_smooth: bool = False

    jobs = {}

    def kill(process):
        try:
            if os.name == 'posix':
                # The multiprocessing resource tracker ignores TERM and retires
                # named semaphores after its worker pipe closes.
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.kill()
        except ProcessLookupError:
            pass

    async def remove(identity):
        job = jobs.pop(identity, None)
        if not job:
            return
        job['cancelled'] = True
        process = job.get('process')
        if process and process.returncode is None:
            kill(process)
        await job['task']
        job['directory'].cleanup()

    def lookup(identity):
        if identity not in jobs:
            raise HTTPException(404, 'EM map expired or was cleared. Calculate again.')
        job = jobs[identity]
        job['touched'] = time.monotonic()
        return job

    async def work(job, payload):
        try:
            process = await asyncio.create_subprocess_exec(solver_python(), '-m', 'backend.physics.em_snapshot_worker', str(job['path']),
                cwd=root, start_new_session=os.name == 'posix', stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                env={**os.environ, 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'NUMBA_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'TMPDIR': str(job['path'])})
            job['process'] = process
            if job.get('cancelled'):
                kill(process)
            else:
                process.stdin.write(json.dumps(payload).encode())
                await process.stdin.drain()
                process.stdin.close()
            while process.returncode is None:
                try:
                    await asyncio.wait_for(process.wait(), 1)
                except TimeoutError:
                    if time.monotonic() - job['touched'] > 120:
                        job['error'] = 'EM calculation stopped after the client disconnected.'
                        kill(process)
            await process.wait()
            if process.returncode and not job.get('cancelled'):
                error = job['path'] / 'error.json'
                job['error'] = json.loads(error.read_text())['error'] if error.exists() else job.get('error', 'EM worker stopped without a result.')
        except Exception as exc:
            job['error'] = str(exc)
        finally:
            process = job.get('process')
            if process is not None:
                # Also retire children if the leader failed before pool shutdown.
                kill(process)
                await process.wait()
            if not job.get('cancelled') and not job.get('error') and not (job['path'] / 'result.json').exists():
                job['error'] = 'EM worker stopped without a complete map.'
            job['done'] = True
            lock.release()

    previous = router.lifespan_context
    @asynccontextmanager
    async def lifespan(app):
        async with previous(app) as state:
            try:
                yield state
            finally:
                for identity in list(jobs):
                    await remove(identity)
    router.lifespan_context = lifespan

    @router.post('/maps')
    async def start(payload: MapRequest):
        if not solver_python():
            raise HTTPException(503, 'EM solver is not installed.')
        for identity, job in list(jobs.items()):
            if job['done'] and time.monotonic() - job['touched'] > 1800:
                await remove(identity)
        if lock.locked() or len(jobs) >= 4:
            raise HTTPException(409, 'Another EM analysis is running or four maps are retained. Clear an existing map first.')
        await lock.acquire()
        try:
            scratch = Path(os.environ.get('NADOC_TEST_SCRATCH_ROOT') or tempfile.gettempdir())
            mount = os.environ.get('NADOC_TEST_SCRATCH_MOUNT')
            if (not scratch.is_dir() or shutil.disk_usage(scratch).free < 512 * 1024**2 or
                (mount and (not Path(mount).is_mount() or not scratch.resolve().is_relative_to(Path(mount).resolve())))):
                raise HTTPException(507, 'Insufficient or unavailable scratch storage for EM map tiles.')
            directory = tempfile.TemporaryDirectory(prefix='nadoc-em-map-', dir=scratch)
            identity = uuid.uuid4().hex
            job = dict(directory=directory, path=Path(directory.name), done=False, touched=time.monotonic(), download_lock=asyncio.Lock())
            jobs[identity] = job
            job['task'] = asyncio.create_task(work(job, payload.model_dump()))
            return {'id': identity}
        except BaseException:
            lock.release()
            raise

    @router.get('/maps/{identity}')
    async def progress(identity: str):
        job = lookup(identity)
        path = job['path'] / 'progress.json'
        entry = json.loads(path.read_text()) if path.exists() else {'stage': 'Starting EM worker'}
        result = job['path'] / 'result.json'
        return {'status': 'failed' if job.get('error') else 'complete' if job['done'] and result.exists() else 'running',
                'error': job.get('error'), 'progress': entry,
                'result': json.loads(result.read_text()) if job['done'] and result.exists() else None}

    @router.get('/maps/{identity}/tiles/{ordinal}')
    async def tile(identity: str, ordinal: int, smooth: bool = False, minimum: float | None = Query(default=None, ge=0, le=1000, allow_inf_nan=False)):
        job = lookup(identity)
        if not job['done'] or job.get('error'):
            raise HTTPException(409, 'Wait for the complete, converged map.')
        def encode():
            result = read_frame(job['path'] / 'tiles', ordinal)
            result['intensity'] = result['intensity'].reshape(-1)
            result['outside'] = result['outside'].reshape(-1)
            if smooth:
                connectivity_path = job['path'] / f'smooth-{ordinal:06d}.npy'
                connectivity = np.load(connectivity_path, mmap_mode='r', allow_pickle=False) if connectivity_path.exists() else None
                return encode_display_result(result, minimum=minimum, connectivity=connectivity)
            result.pop('interpolation_boundary', None)
            return orjson.dumps(result, option=orjson.OPT_SERIALIZE_NUMPY)
        try:
            return Response(await asyncio.to_thread(encode), media_type='application/json')
        except (IndexError, FileNotFoundError):
            raise HTTPException(404, 'EM tile does not exist.') from None

    @router.get('/maps/{identity}/download')
    async def download(identity: str):
        job = lookup(identity)
        if not job['done'] or job.get('error'):
            raise HTTPException(409, 'Wait for the complete, converged map.')
        destination = job['path'] / 'field.zip'
        async with job['download_lock']:
            if not destination.exists():
                await asyncio.to_thread(shutil.make_archive, str(job['path'] / 'field'), 'zip', job['path'] / 'tiles')
        return FileResponse(destination, filename='em-field-tiles.zip', media_type='application/zip')

    @router.delete('/maps/{identity}')
    async def cancel(identity: str):
        await remove(identity)
        return {'cancelled': True}
