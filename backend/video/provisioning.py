"""Bounded retries for explicitly rejected video allocations, before billing."""
import asyncio

from backend.core.runpod_api import RunpodCapacityError, RunpodClient


class VideoRunpodClient(RunpodClient):
    def __init__(self, *args, waiting, **kwargs):
        super().__init__(*args, **kwargs)
        self.waiting = waiting

    async def create_pod(self, payload):
        # Do not retry timeouts/unknown failures: allocation might have succeeded.
        # Keep the original expiry, resource requirements, GPU and price checks.
        for attempt in range(3):
            try:
                return await super().create_pod(payload)
            except RunpodCapacityError:
                if attempt == 2:
                    raise RunpodCapacityError(
                        'RunPod could not allocate your selected GPU after 3 attempts. '
                        'No pod was rented. Saved frames are intact; try Resume later '
                        'or finish locally.'
                    ) from None
                self.waiting(
                    f'Waiting for RunPod GPU capacity; retry {attempt + 2}/3 in 20 seconds. '
                    'No pod rented; saved frames are intact.'
                )
                await asyncio.sleep(20)
