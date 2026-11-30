"""Bundle the browser-free Smooth EM runtime for the dedicated renderer."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    'backend/__init__.py', 'backend/physics/__init__.py',
    'backend/physics/em_native.py', 'backend/physics/em_volume_archive.py',
    'backend/rendering/em_interpolation.py', 'backend/rendering/em_native_volume.py',
    'backend/rendering/em_package.py', 'scripts/build_smooth_em.py',
    'native/smooth_em/volume.cpp', 'native/smooth_em/field.cpp',
    'native/smooth_em/renderer_requirements.txt', 'native/smooth_em/RENDERER.md',
)


def bundle(destination):
    # Explicit files only: no workspace, browser, engine binaries or credentials.
    contents = {}
    for name in FILES:
        path = ROOT/name
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f'Runtime source must not be a symlink: {name}')
        contents[name] = path.read_bytes()
    receipt = {name: hashlib.sha256(data).hexdigest() for name, data in contents.items()}
    contents['runtime-manifest.json'] = (json.dumps({'format': 'nadoc-em-runtime-v1',
        'files': receipt}, indent=2)+'\n').encode()
    with Path(destination).open('xb') as output:
        with tarfile.open(fileobj=output, mode='w:gz') as archive:
            for name, data in contents.items():
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(data), 0o644
                archive.addfile(info, io.BytesIO(data))
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    bundle(parser.parse_args().destination)
