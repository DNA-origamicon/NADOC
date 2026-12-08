"""Run in the isolated pinned engine: compare blocked coefficients with native MiePy."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import miepy
from backend.physics.em_block_solve import solve_blocked
from backend.physics.em_shell import apply_shell
from backend.physics.em_analysis import gold_permittivity
from backend.physics.em_field_evaluator import exterior_electric_field

for coated in (False,True):
    positions=np.array([[i*24.,(i%2)*2.,0.] for i in range(19)])
    kwargs=dict(position=positions,radius=5.,material=miepy.constant_material(eps=gold_permittivity()),
                source=miepy.sources.plane_wave([1,0]),wavelength=520,lmax=4,medium=miepy.constant_material(index=1.333),method=miepy.solver.exact)
    native=miepy.sphere_cluster(**kwargs)
    blocked=miepy.sphere_cluster(**kwargs,interactions=False)
    if coated:
        apply_shell(native,np.ones(19),1.7)
        apply_shell(blocked,np.ones(19),1.7)
    solve_blocked(blocked)
    np.testing.assert_allclose(blocked.p_inc,native.p_inc,rtol=1e-7,atol=1e-8)
    points=positions+np.array([0,7.,3.])
    np.testing.assert_allclose(exterior_electric_field(blocked,points),exterior_electric_field(native,points),rtol=1e-7,atol=1e-8)
print('native bare/coated coefficient and field parity passed')
