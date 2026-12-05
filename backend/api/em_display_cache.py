"""Encoded EM display payloads, computed once per committed frame off the API.

A trajectory EM frame's display payload (field samples + Delaunay display
connectivity, serialized as JSON) used to be rebuilt on every GET inside the API
process. Moving particles defeat the coordinate-keyed connectivity cache, so each
fetch re-triangulated, serialized behind a global lock and competed with uploads
for the API interpreter; video preparation fetched each field more than once.

Here each frame is encoded exactly once, in a separate process, into a file next
to its archive. Frames are warmed in the background as the solver commits them,
so playback/export fetches become file reads. Bytes are identical to the former
per-request encoding. No molecular or document state is involved.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import Executor, ProcessPoolExecutor
import multiprocessing
import os
from pathlib import Path
import uuid

WARM_AHEAD = 4   # global background limit; bounds delay before an on-demand encode


def _encode_to_file(volumes: str, ordinal: int, target: str) -> int:
    from backend.api.em_trajectory_jobs import encode_frame
    body = encode_frame(Path(volumes), ordinal)
    temporary = f'{target}.{uuid.uuid4().hex}.tmp'
    # Never recreate a deleted archive: only the display folder is created here.
    Path(temporary).parent.mkdir(exist_ok=True)
    try:
        with open(temporary, 'wb') as stream:
            stream.write(body)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return len(body)


def _default_executor() -> Executor:
    return ProcessPoolExecutor(max_workers=max(1, min(2, (os.cpu_count() or 2) // 4)),
                               mp_context=multiprocessing.get_context('spawn'))


class DisplayCache:
    def __init__(self, executor_factory=_default_executor):
        self._factory, self._executor = executor_factory, None
        self._pending: dict[tuple[str, int], asyncio.Future] = {}

    @staticmethod
    def path(volumes: Path, ordinal: int) -> Path:
        return Path(volumes).parent/'display'/f'{ordinal:06d}.json'

    def _submit(self, volumes: Path, ordinal: int) -> asyncio.Future:
        key = (str(volumes), ordinal)
        future = self._pending.get(key)
        if future is None:
            if self._executor is None:
                self._executor = self._factory()
            loop = asyncio.get_running_loop()
            future = loop.run_in_executor(self._executor, _encode_to_file, str(volumes), ordinal,
                                          str(self.path(volumes, ordinal)))
            self._pending[key] = future
            def retire(completed, k=key):
                if self._pending.get(k) is completed:
                    self._pending.pop(k, None)
            future.add_done_callback(retire)
        return future

    async def get(self, volumes: Path, ordinal: int) -> Path:
        target = self.path(volumes, ordinal)
        if not target.is_file():
            await asyncio.shield(self._submit(volumes, ordinal))
        return target

    def warm(self, volumes: Path, ordinals) -> int:
        """Bound speculative work across archives sharing the same executor."""
        inflight = len(self._pending)
        started = 0
        for ordinal in ordinals:
            if inflight + started >= WARM_AHEAD:
                break
            if (str(volumes), ordinal) in self._pending or self.path(volumes, ordinal).is_file():
                continue
            future = self._submit(volumes, ordinal)
            future.add_done_callback(lambda f: f.cancelled() or f.exception())   # never an unretrieved error
            started += 1
        return started

    def forget(self, volumes: Path) -> None:
        for (folder, ordinal), future in list(self._pending.items()):
            if folder == str(volumes):
                self._pending.pop((folder, ordinal), None)
                future.cancel()

    def shutdown(self) -> None:
        for future in list(self._pending.values()):
            future.cancel()
        self._pending.clear()
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None
