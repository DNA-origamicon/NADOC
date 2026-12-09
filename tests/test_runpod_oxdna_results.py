import asyncio
import json
from pathlib import Path

import pytest

from backend.core.runpod_oxdna_results import download_results


class Volume:
    def __init__(self, files, *, truncated=False):
        self.files, self.truncated = files, truncated

    async def file_sizes(self):
        return {name: len(data) for name, data in self.files.items()}

    async def sftp_get(self, source, target):
        data = self.files[source.removeprefix('/job/')]
        Path(target).write_bytes(data[:-1] if self.truncated else data)


def test_all_artifacts_and_remote_metadata_preserved(tmp_path):
    (tmp_path / 'job.json').write_text('{"status":"completed"}')
    (tmp_path / 'runpod_spend.json').write_text('closed ledger')
    files = {'job.json': b'{"status":"running"}', '3_equil/trajectory.dat': b'frames',
             '3_equil/observables/custom.dat': b'custom', 'manifest.json': b'{}',
             'runpod_spend.json': b'open ledger'}
    receipt = asyncio.run(download_results(Volume(files), '/job', tmp_path))
    assert json.loads((tmp_path / 'job.json').read_text())['status'] == 'completed'
    assert (tmp_path / 'runpod_remote/job.json').read_bytes() == files['job.json']
    assert (tmp_path / 'runpod_spend.json').read_text() == 'closed ledger'
    assert (tmp_path / 'runpod_remote/runpod_spend.json').read_bytes() == b'open ledger'
    assert (tmp_path / '3_equil/trajectory.dat').read_bytes() == b'frames'
    assert (tmp_path / '3_equil/observables/custom.dat').read_bytes() == b'custom'
    assert len(receipt['files']) == 5
    assert json.loads((tmp_path / 'runpod_download.json').read_text()) == receipt


def test_partial_transfer_preserves_previous_trajectory_and_cannot_complete(tmp_path):
    target = tmp_path / 'trajectory.dat'
    target.write_bytes(b'previous complete frames')
    with pytest.raises(RuntimeError, match='Incomplete download'):
        asyncio.run(download_results(Volume({'trajectory.dat': b'new frames'}, truncated=True), '/job', tmp_path))
    assert target.read_bytes() == b'previous complete frames'
    assert not list(tmp_path.glob('*.download-part'))
    assert not (tmp_path / 'runpod_download.json').exists()


@pytest.mark.parametrize('name', ['../outside', '/absolute'])
def test_remote_paths_cannot_escape_job(tmp_path, name):
    with pytest.raises(ValueError, match='Unsafe remote result path'):
        asyncio.run(download_results(Volume({name: b'data'}), '/job', tmp_path))


def test_live_ssh_inventory_also_downloads_trajectory(tmp_path):
    from types import SimpleNamespace

    class SSH:
        async def run(self, command):
            assert command.startswith('python3 -c ')
            return SimpleNamespace(rc=0, stdout=json.dumps({'stage/trajectory.dat': 6}), stderr='')

        async def sftp_get(self, source, target):
            assert source == '/job/stage/trajectory.dat'
            Path(target).write_bytes(b'frames')

    asyncio.run(download_results(SSH(), '/job', tmp_path))
    assert (tmp_path / 'stage/trajectory.dat').read_bytes() == b'frames'
