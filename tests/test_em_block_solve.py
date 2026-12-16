"""Independent dense oracle for disk-block operator indexing and solver residual."""
import sys
from types import SimpleNamespace
import numpy as np

from backend.physics.em_block_solve import solve_blocked


def test_blocked_coupling_matches_dense_across_partial_blocks(monkeypatch):
    count, order = 19, 1
    width=6
    rng=np.random.default_rng(31)
    matrix=(rng.normal(size=(count*width,)*2)+1j*rng.normal(size=(count*width,)*2))*.001
    for i in range(count):
        matrix[i*width:(i+1)*width,i*width:(i+1)*width]=0
    def aggregate(positions, mie, k):
        indices=np.concatenate([np.arange(int(p[0])*width,(int(p[0])+1)*width) for p in positions])
        return matrix[np.ix_(indices,indices)]
    monkeypatch.setitem(sys.modules,'miepy',SimpleNamespace(interactions=SimpleNamespace(sphere_aggregate_tmatrix=aggregate),
        mode_indices=lambda l:[(i,1,i-1) for i in range(3)]))
    source=rng.normal(size=(count,2,3)).astype(complex)
    cluster=SimpleNamespace(radius=np.ones(count),position=np.array([[i,0,0] for i in range(count)]),lmax=order,
        mie_scat=np.full((count,2,order),.3+0j),mie_int=np.full((count,2,order),.7+0j),
        material_data=SimpleNamespace(k_b=1),p_src=source,p_inc=np.zeros_like(source),p_scat=np.zeros_like(source),p_int=np.zeros_like(source))
    stages=[]
    residual=solve_blocked(cluster,lambda **kw:stages.append(kw))
    expected=np.linalg.solve(np.eye(count*width)+matrix,source.reshape(-1)).reshape(source.shape)
    np.testing.assert_allclose(cluster.p_inc,expected,atol=1e-9)
    np.testing.assert_allclose(cluster.p_scat,expected*.3,atol=1e-9)
    assert residual<1e-8
    assert any(p.get('completed')==p.get('total')==6 for p in stages)


def test_native_coated_and_bare_parity():
    import os
    import subprocess
    from backend.api.routes_em_analysis import solver_python
    executable=solver_python()
    if not executable:
        import pytest
        pytest.skip('Optional isolated EM engine unavailable')
    process=subprocess.run([executable,'tests/em_block_oracle.py'],capture_output=True,text=True,timeout=180,
        env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','NUMBA_NUM_THREADS':'1'})
    assert process.returncode==0,process.stdout+process.stderr


def test_preconditioned_iteration_checks_equations_in_both_bases():
    from backend.physics.em_balance import checked_solve, factors
    from scipy.special import spherical_jn

    cluster = SimpleNamespace(radius=np.array([5.]), optical_thickness=np.array([1.]),
                              material_data=SimpleNamespace(k_b=.016), lmax=16,
                              mie_scat=np.full((1, 2, 16), 1e-12))
    degrees = np.array([0, 15])
    cluster.mie_scat[:, :, 15] = 1e-70
    scale = factors(cluster, degrees, 'stout')
    np.testing.assert_allclose(scale[:2], .096*spherical_jn([1,16], .096))
    np.testing.assert_allclose(factors(cluster, degrees, 'mie'), [1e-6, 1e-35]*2)
    assert scale[0]/scale[1] > 1e28
    coupling = np.array([[0,.15],[.25,0]],complex)
    b = np.array([1.,2.],complex)
    for method in ('gmres','bicgstab'):
        solution, checks = checked_solve(b, scale[:2], lambda: [(0, coupling)], method)
        expected = np.linalg.solve(np.eye(2)+coupling, b*scale[:2])
        np.testing.assert_allclose(solution*scale[:2], expected, rtol=1e-10)
        assert checks['residual'] < 1e-10 and checks['backward_error'] < 1e-10


def test_success_status_without_solution_is_rejected(monkeypatch):
    from backend.physics import em_balance
    import pytest
    monkeypatch.setattr(em_balance, 'gmres', lambda op, rhs, **kw: (np.zeros_like(rhs), 0))
    with pytest.raises(ValueError, match='did not converge'):
        em_balance.checked_solve(np.ones(2,complex), np.ones(2), lambda: [(0, np.zeros((2,2)))])
