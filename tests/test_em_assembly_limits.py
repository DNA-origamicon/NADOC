"""Assembly optical snapshots, admission and bounded geometry memory."""
import json
import os
import subprocess

import numpy as np
import pytest
from pydantic import ValidationError

from backend.api.routes_em_analysis import EMRequest, solver_python
from backend.physics.em_analysis import analysis_geometry
from backend.physics.em_limits import admit_multipole_order, exterior_mask


def particles(count):
    return [dict(id=f'instance-{i}:gold', diameter_nm=5,
                 center_nm=[15 * (i % 5), 15 * (i // 5), 0]) for i in range(count)]


def test_assembly_admission_and_complete_geometry():
    snapshot = particles(64)
    assert len(EMRequest(particles=snapshot).particles) == 64
    assert len(EMRequest(particles=particles(100)).particles) == 100
    assert len(analysis_geometry(particles(100))[0]) == 100
    geometry = analysis_geometry(snapshot)
    assert len(geometry[0]) == 64
    assert len(geometry[-1]) == 64 * 63 // 2
    with pytest.raises(ValidationError):
        EMRequest(particles=particles(1025))
    with pytest.raises(ValueError, match='1–1024'):
        analysis_geometry(particles(1025))


def test_memory_admission_keeps_convergence_honest():
    assert admit_multipole_order(20, 6) < 2 * 1024**3
    assert admit_multipole_order(64, 6) < 4 * 1024**3
    with pytest.raises(ValueError, match='before convergence'):
        admit_multipole_order(64, 12)


def test_exterior_mask_matches_broadcast_oracle():
    random = np.random.default_rng(123)
    centers = random.normal(size=(64, 3))
    points = random.normal(size=(301, 3))
    radii = random.uniform(.05, .3, size=64)
    expected = np.all(np.linalg.norm(points[:, None] - centers, axis=2) > radii + .05, axis=1)
    np.testing.assert_array_equal(exterior_mask(points, centers, radii), expected)


@pytest.mark.slow
@pytest.mark.parametrize("count,coated", [(20, False), (20, True), (64, False)])
def test_assembly_coupled_field_converges_and_preserves_mirror_symmetry(count, coated):
    executable = solver_python()
    if not executable:
        pytest.skip('Optional isolated EM engine not installed')
    snapshot = particles(count)
    if count == 64:
        snapshot = [dict(id=f"repeat-{i}", diameter_nm=5, center_nm=[15*(i%8),15*(i//8),0]) for i in range(count)]
    payload = dict(particles=snapshot, resolution=25, sampling='uniform',
                   wavelength_nm=520, shell={'model': 'manual', 'thickness_nm': 1, 'refractive_index': 1.7} if coated else {'model': 'none'})
    process = subprocess.run([executable, '-m', 'backend.physics.em_analysis'],
        input=json.dumps(payload), capture_output=True, text=True, timeout=180,
        env={**os.environ, 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'NUMBA_NUM_THREADS': '1'})
    assert process.returncode == 0, process.stdout + process.stderr
    result = json.loads(process.stdout)
    assert len(result['inputs']['particles']) == count
    assert result['probe_relative_error'] < .01
    values = np.array(result['intensity']).reshape(result['shape'])
    assert np.isfinite(values).all()
    assert values.max() > 1
    np.testing.assert_allclose(values, values[:, ::-1, :], atol=1e-4, rtol=1e-4)
