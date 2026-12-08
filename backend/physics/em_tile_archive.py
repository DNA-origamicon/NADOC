"""Finalize completion-ordered tile writes into an ordinal-addressed archive."""
from pathlib import Path
from tempfile import TemporaryDirectory


def order_tiles(archive):
    rows = sorted(archive.manifest['frames'], key=lambda row: row['frame_index'])
    if [row['frame_index'] for row in rows] != list(range(len(rows))):
        raise ValueError('EM tile archive is incomplete or has duplicate indices')
    # Stage every file before renaming any destination: permutations must never
    # overwrite another tile. Nothing is readable through the API until finish.
    with TemporaryDirectory(prefix='order-', dir=archive.path) as temporary:
        staging = Path(temporary)
        for index, row in enumerate(rows):
            filename = f'frame-{index:06d}.npz'
            (archive.path / row['file']).rename(staging / filename)
            row['file'] = filename
        for row in rows:
            (staging / row['file']).rename(archive.path / row['file'])
    archive.manifest['frames'] = rows
