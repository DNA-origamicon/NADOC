"""Host-owned, exact-source execution for registered older NP engine pins.

Archives are code shipped by NADOC, never paths or executable content supplied
by a document. Commands still pass the native interpreter and its runtime checks.
JSON is the only boundary between model classes from different implementations.
"""
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import zipfile

from backend.core.part_command_errors import CommandContractError

ROOT = Path(__file__).resolve().parents[2]
IMPLEMENTATION = '9e0cfc968b14755491f8eecfd0bf294aeff8c87e55802c7e8d9a61eec4051938'
ARCHIVES = {IMPLEMENTATION: ('np-fitting-9e0cfc968b147.zip',
    'd61564c83163de9740b0e5489a3e41faffa9c8f1ff6d02edfde35d0ce11b0d05')}
FITTING_KINDS = frozenset({'nanoparticle-attach-overhang', 'nanoparticle-bound-move',
                          'nanoparticle-connection-relax', 'nanoparticle-patch'})
APPLICATION_KINDS = frozenset({'nanoparticle-connection-version-create',
                              'nanoparticle-connection-version-patch'})
KINDS = FITTING_KINDS | APPLICATION_KINDS
MAX_INPUT, MAX_OUTPUT = 32_000_000, 64_000_000


def _fail(detail, code='engine_unavailable'):
    raise CommandContractError(detail, code=code)


def _command_pin(kind, params):
    """Select only native numerical contracts; child parsing validates the rest."""
    if not isinstance(params, dict):
        return None
    if kind in FITTING_KINDS and 'np_fitting_version' in params:
        pin = params.get('engine')
    elif kind in APPLICATION_KINDS and 'nanoparticle_application_version' in params:
        pin = params.get('placement_engine')
    else:
        return None
    return pin if isinstance(pin, dict) else None


def archive_files(identity):
    """Verify the complete trusted bundle before creating any executable files."""
    from backend.core.part_numerical_runtime import digest
    record = ARCHIVES.get(identity)
    if record is None:
        _fail('The authored nanoparticle engine is not installed')
    name, expected = record
    try:
        data = (ROOT / 'backend/engine_archives' / name).read_bytes()
    except OSError:
        _fail('The registered nanoparticle engine archive is unavailable')
    if hashlib.sha256(data).hexdigest() != expected:
        _fail('The installed nanoparticle engine archive has changed', 'engine_mismatch')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len({e.filename for e in entries}) != len(entries) or sum(e.file_size for e in entries) > 3_000_000:
            _fail('Invalid nanoparticle engine archive inventory')
        metadata = json.loads(archive.read('manifest.json'))
        manifest = metadata['manifest']
        if digest(manifest) != identity or metadata['engine']['implementation_sha256'] != identity:
            _fail('Nanoparticle engine manifest differs from its registered pin', 'engine_mismatch')
        files = manifest['files']
        if set(archive.namelist()) != set(files) | {'manifest.json'}:
            _fail('Nanoparticle engine archive has unregistered members')
        result = {}
        for name, expected in files.items():
            path = PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts or not name.startswith('backend/') or '\\' in name:
                _fail('Invalid nanoparticle engine source path')
            payload = archive.read(name)
            if hashlib.sha256(payload).hexdigest() != expected:
                _fail('Archived nanoparticle source differs from its pin', 'engine_mismatch')
            result[name] = payload
        return result


@contextmanager
def materialize(identity):
    files = archive_files(identity)
    with tempfile.TemporaryDirectory(prefix='nadoc-pinned-engine-') as directory:
        root = Path(directory)
        # Unpinned host helpers retain the current implementation. Pinned code
        # and data are real files, so their original __file__-relative checks
        # resolve against the archived implementation, not the mutable checkout.
        for source in (ROOT / 'backend').rglob('*'):
            if not source.is_file() or '__pycache__' in source.parts or 'engine_archives' in source.parts:
                continue
            name = source.relative_to(ROOT).as_posix()
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if name not in files:
                target.symlink_to(source)
        for name, data in files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        yield root


def execute(identity, kind, design, params, *, timeout=120):
    pin = _command_pin(kind, params)
    if pin is None or pin.get('implementation_sha256') != identity:
        _fail('Command does not belong to the selected nanoparticle engine', 'engine_mismatch')
    request = json.dumps({'kind': kind, 'design': design.model_dump(mode='json'), 'params': params},
                         separators=(',', ':'), allow_nan=False).encode()
    if len(request) > MAX_INPUT:
        _fail('Archived engine input exceeds the native fitting transport bound', 'engine_input_limit')
    import psutil
    from backend.core.runpod_watchdog import process_start_ticks
    ticks = process_start_ticks(os.getpid())
    parent_token = f'ticks:{ticks}' if ticks is not None else f'created:{psutil.Process().create_time()}'
    with materialize(identity) as root:
        command = [sys.executable, '-I', str(ROOT / 'backend/api/pinned_np_engine_child.py'),
                   str(root), identity, str(os.getpid()), parent_token]
        env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'OMP_NUM_THREADS': '1',
               'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
        try:
            completed = subprocess.run(command, input=request, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, env=env, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            _fail('Archived nanoparticle execution exceeded its deadline', 'engine_timeout')
        if completed.returncode or not completed.stdout or len(completed.stdout) > MAX_OUTPUT:
            _fail('Archived nanoparticle engine failed without a bounded result')
        result = json.loads(completed.stdout)
        if 'error' in result:
            _fail(result['error']['detail'], result['error']['code'])
        from backend.core.models import Design
        return Design.model_validate(result['design'])


def dispatch(kind, design, params):
    """Only an explicit installed older pin selects archived execution."""
    pin = _command_pin(kind, params)
    if pin is None:
        return None
    identity = pin.get('implementation_sha256')
    if identity not in ARCHIVES:
        return None  # The ordinary engine reports unknown/mismatched pins.
    from backend.core.part_np_fitting_contract import implementation_manifest
    from backend.core.part_numerical_runtime import digest
    if identity == digest(implementation_manifest()):
        return None
    return execute(identity, kind, design, params)
