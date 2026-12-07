"""Atomic diagnostic records and fail-closed checkpoints for unattended campaigns."""
import hashlib
import json
import os
from pathlib import Path

LABEL = 'A/B diagnostic — not an authored design or approved production geometry.'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f'.{os.getpid()}.tmp')
    with temporary.open('w') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    temporary.replace(path)


def read(path):
    return json.loads(Path(path).read_text())


def verify_files(root, hashes):
    for name, expected in hashes.items():
        path = Path(root) / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f'CHECKPOINT_MISMATCH: {path}')


def seal(root, name, files, **extra):
    write(Path(root)/name, dict(label=LABEL, files={str(p.relative_to(root)):sha(p) for p in files}, **extra))


def completed(root):
    path = Path(root)/'complete.json'
    if not path.exists():
        return False
    receipt = read(path)
    verify_files(root, receipt['files'])
    if not receipt.get('replay_exact'):
        raise ValueError(f'UNVERIFIED_CHECKPOINT: {root}')
    return True


def cases(angles, families, directions, phases=None):
    result = []
    for angle in angles:
        for direction in directions:
            for family in families:
                period, origin = (21,84) if family == 'hc' else (32,100)
                for offset in range(period) if phases is None else phases:
                    if not 0 <= offset < period:
                        raise ValueError(f'Phase offset {offset} outside {family} period {period}')
                    position = origin + offset
                    result.append(dict(name=f'{family}-a{angle}-d{direction}-bp{position}', family=family,
                        angle=angle, direction=direction, position=position, phase=position%period,
                        phase_offset=offset, period=period))
    if len({s['name'] for s in result}) != len(result):
        raise ValueError('Duplicate case parameters')
    return result
