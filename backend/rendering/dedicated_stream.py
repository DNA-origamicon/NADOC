"""Append-only, bounded graphics producer/consumer protocol for video exports."""
import asyncio
import hashlib
import json
import time
from pathlib import Path

from .dedicated_package import RenderPackage

QUEUE_FRAMES = 4
PRODUCER_TIMEOUT = 600


class StreamCancelled(Exception):
    pass


class FrameStream:
    def __init__(self, path):
        self.path = Path(path)
        raw = (self.path/'stream.json').read_bytes()
        self.header = json.loads(raw)
        self.digest = hashlib.sha256(raw).hexdigest()
        self.encode_spec = {**self.header, 'frames': [None] * self.header['frame_count']}

    async def wait(self, path, cancel_file):
        while not path.exists():
            if cancel_file and Path(cancel_file).exists():
                raise StreamCancelled()
            receipt = json.loads((self.path.parent/'job.json').read_text())
            if receipt['status'] in ('failed', 'cancelled'):
                raise RuntimeError(receipt.get('error') or 'Graphics producer stopped')
            if time.time() - receipt.get('producer_updated_at', 0) > PRODUCER_TIMEOUT:
                raise RuntimeError('Graphics producer disconnected while renderer was waiting')
            await asyncio.sleep(.1)

    async def frames(self, cancel_file, on_progress=None):
        previous = None
        consumed = []
        for ordinal in range(self.header['frame_count']):
            name = f'frame-{ordinal:06d}.json'
            if on_progress and not (self.path/name).exists():
                on_progress({'stage':'rendering','completed':ordinal,'checkpoint':True,
                             'detail':f'Waiting for prepared frame {ordinal+1}'})
            await self.wait(self.path/name, cancel_file)
            source = RenderPackage(self.path, manifest=name)
            if any(source.spec[k] != self.header[k] for k in ('width', 'height', 'fps')) or len(source.spec['frames']) != 1:
                raise ValueError('Stream frame differs from header')
            consumed.append(source.digest)
            frame = source.spec['frames'][0]
            if previous is not None and frame['index'] != previous + 1:
                raise ValueError('Stream frame identities must be consecutive')
            previous = frame['index']
            yield ordinal, source, frame
        await self.wait(self.path/'sealed.json', cancel_file)
        seal = json.loads((self.path/'sealed.json').read_text())
        hashes = [hashlib.sha256((self.path/f'frame-{i:06d}.json').read_bytes()).hexdigest()
                  for i in range(self.header['frame_count'])]
        if seal != hashes or seal != consumed:
            raise ValueError('Sealed stream changed')


async def package_frames(source):
    for ordinal, frame in enumerate(source.spec['frames']):
        yield ordinal, source, frame
