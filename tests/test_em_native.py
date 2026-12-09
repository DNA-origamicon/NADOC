"""Compiled boundary checks, isolated artifacts and independent MiePy oracle."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from backend.physics import em_native
from backend.api.routes_em_analysis import solver_python

ROOT = Path(__file__).resolve().parents[1]


def test_shipped_wasm_matches_build_receipt():
    from scripts.build_smooth_em import source_hash
    binary = ROOT / 'frontend/public/smooth-em.wasm'
    receipt = json.loads(binary.with_suffix('.wasm.json').read_text())
    assert receipt['abi'] == 1
    assert receipt['source_sha256'] == source_hash()
    assert receipt['binary_sha256'] == hashlib.sha256(binary.read_bytes()).hexdigest()


@pytest.fixture(scope='module')
def compiled(tmp_path_factory):
    if not shutil.which('c++'):
        pytest.skip('C++ compiler unavailable')
    path = tmp_path_factory.mktemp('smooth-em') / 'libsmooth_em.so'
    subprocess.run(['c++', '-std=c++17', '-O3', '-ffp-contract=off', '-fcx-limited-range', '-fPIC', '-shared',
                    str(ROOT/'native/smooth_em/volume.cpp'), str(ROOT/'native/smooth_em/field.cpp'),
                    '-o', str(path)], check=True, timeout=60)
    return path


def test_native_field_independent_miepy_oracle(compiled):
    executable = solver_python()
    if not executable:
        pytest.skip('Optional MiePy engine unavailable')
    result = subprocess.run([executable, 'tests/em_evaluator_oracle.py'], cwd=ROOT,
        capture_output=True, text=True, timeout=90, env={**os.environ,
        'PYTHONPATH': str(ROOT), 'NADOC_EM_NATIVE': 'required', 'NADOC_EM_NATIVE_LIBRARY': str(compiled),
        'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'NUMBA_NUM_THREADS': '1'})
    assert result.returncode == 0, result.stdout + result.stderr


def test_native_cell_boundary_and_invalid_indices(compiled):
    lib = ctypes.CDLL(str(compiled))
    d = ctypes.POINTER(ctypes.c_double)
    lib.smooth_em_prepare.argtypes = [d, d, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32),
                                     ctypes.c_uint32, d, ctypes.c_double, ctypes.POINTER(ctypes.c_float)]
    xyz = np.array([[.001,0,0],[0,1,0],[0,0,1],[0,0,0]], dtype=np.float64)
    values = np.array([100,1,1,1], dtype=np.float64)
    ids = np.array([0,1,2,3], dtype=np.uint32)
    pose = np.array([0,0,0,1,0,0,0,1,0,0,0,1], dtype=np.float64)
    output = np.full(28, -1, dtype=np.float32)
    def run():
        return lib.smooth_em_prepare(xyz.ctypes.data_as(d), values.ctypes.data_as(d), 4,
            ids.ctypes.data_as(ctypes.POINTER(ctypes.c_uint32)), 1, pose.ctypes.data_as(d), 3,
            output.ctypes.data_as(ctypes.POINTER(ctypes.c_float)))
    assert run() == 1
    np.testing.assert_array_equal(output[24:], values)
    np.testing.assert_allclose(output[12:16], [1000,0,0,0], rtol=1e-7)
    ids[0] = 4
    assert run() == -1


def test_explicit_native_configuration_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv('NADOC_EM_NATIVE_LIBRARY', str(tmp_path/'missing.so'))
    monkeypatch.setenv('NADOC_EM_NATIVE', 'off')
    assert em_native.runtime() is None
    monkeypatch.setenv('NADOC_EM_NATIVE', 'required')
    with pytest.raises(RuntimeError, match='missing'):
        em_native.runtime()
    monkeypatch.setenv('NADOC_EM_NATIVE', 'all')
    with pytest.raises(ValueError):
        em_native.runtime()


def test_native_parallel_tiles_and_process_connectivity_oracle(compiled):
    executable = solver_python()
    if not executable:
        pytest.skip('Optional MiePy engine unavailable')
    result = subprocess.run([executable, 'tests/em_tile_pipeline_oracle.py'], cwd=ROOT,
        capture_output=True, text=True, timeout=90, env={**os.environ,
        'PYTHONPATH': str(ROOT), 'NADOC_EM_NATIVE': 'required', 'NADOC_EM_NATIVE_LIBRARY': str(compiled),
        'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'NUMBA_NUM_THREADS': '1'})
    assert result.returncode == 0, result.stdout + result.stderr
