"""Complete, atomic retrieval of a prepared oxDNA job's remote files."""
import json
from pathlib import Path, PurePosixPath
import shlex


async def download_results(conn, remote, destination, *, on_update=None):
    """Keep all job artifacts, including trajectories, before releasing compute.

    Supports both a live SSH connection and podless network-volume S3 recovery.
    Never expose a partial trajectory under the filename consumed by the viewer.
    """
    if hasattr(conn, "file_sizes"):
        sizes = await conn.file_sizes()
    else:
        script = (
            "import json,pathlib; p=pathlib.Path(" + repr(remote) + "); "
            "print(json.dumps({str(f.relative_to(p)):f.stat().st_size "
            "for f in p.rglob('*') if f.is_file() and not f.is_symlink()}))"
        )
        result = await conn.run("python3 -c " + shlex.quote(script))
        if result.rc:
            raise RuntimeError("Cannot inventory oxDNA results: " + result.stderr)
        sizes = json.loads(result.stdout)
    if not sizes:
        raise RuntimeError("Remote oxDNA job has no files to retrieve")
    destination = Path(destination)
    paths = []
    for name, size in sizes.items():
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or not path.parts:
            raise ValueError(f"Unsafe remote result path: {name!r}")
        # The uploaded job metadata is a pre-launch snapshot, not the live local
        # lifecycle record. Preserve it separately instead of reverting status.
        managed = {'job.json', 'runpod_spend.json', 'runpod_download.json'}
        target = destination / (PurePosixPath('runpod_remote') / path if name in managed else path)
        if not target.resolve().is_relative_to(destination.resolve()):
            raise ValueError(f"Result path escapes job directory: {name!r}")
        paths.append((name, int(size), target))
    receipt = {'remote_dir': remote, 'files': []}
    for name, size, target in sorted(paths):
        if on_update:
            on_update(f"Downloading {name} ({size:,} bytes)")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + '.download-part')
        try:
            await conn.sftp_get(remote.rstrip('/') + '/' + name, str(temporary))
            if temporary.stat().st_size != size:
                raise RuntimeError(f"Incomplete download of {name}: expected {size} bytes")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        receipt['files'].append({'path': name, 'local_path': str(target.relative_to(destination)), 'bytes': size})
    (destination / 'runpod_download.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt
