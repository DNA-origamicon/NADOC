"""Build the independent Smooth EM C ABI library or its browser WASM kernel.

Use just validate-safe. Native output defaults to the isolated engine directory;
WASM is a small deployment asset with the same checked-in C++ source.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'native/smooth_em'


def source_hash():
    return hashlib.sha256(b''.join((SOURCES / n).read_bytes() for n in ('volume.cpp', 'field.cpp'))).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wasm', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share'))
    output = args.output or (ROOT / 'frontend/public/smooth-em.wasm' if args.wasm else data / 'nadoc/engines/em/native/libsmooth_em.so')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='smooth-em-build-', dir=output.parent) as temporary:
        binary = Path(temporary) / output.name
        if args.wasm:
            command = [sys.executable, '-m', 'ziglang', 'c++', '-target', 'wasm32-freestanding',
                       '-nostdlib', '-fno-exceptions', '-fno-rtti', '-O3', '-ffp-contract=off',
                       '-Wl,--no-entry', '-Wl,--export=smooth_em_abi', '-Wl,--export=smooth_em_prepare',
                       '-Wl,--export=__heap_base', '-Wl,--export-memory', '-Wl,--max-memory=268435456',
                       str(SOURCES / 'volume.cpp'), '-o', str(binary)]
        else:
            command = [*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17', '-O3', '-ffp-contract=off',
                       '-fcx-limited-range', '-fPIC', '-shared', str(SOURCES / 'volume.cpp'), str(SOURCES / 'field.cpp'), '-o', str(binary)]
        subprocess.run(command, check=True, timeout=120)
        binary.replace(output)
    receipt = {'abi': 1, 'source_sha256': source_hash(), 'binary_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
               'target': 'wasm32' if args.wasm else sys.platform}
    output.with_suffix(output.suffix + '.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'output': str(output), **receipt}))


if __name__ == '__main__':
    main()
