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
    cluster=SimpleNamespace(position=np.array([[i,0,0] for i in range(count)]),lmax=order,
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
