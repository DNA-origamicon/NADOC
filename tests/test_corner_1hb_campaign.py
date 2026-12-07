"""Canonical condition coverage and piercing must be explicit admission gates."""
import numpy as np
import pytest

from experiments.corner_1hb_inputs import Condition, conditions, create
from experiments.corner_1hb_solver import passed


def test_whole_intersection_grid_has_all_independent_pairs():
    rows=list(conditions())
    assert len(rows)==len({c.name for c in rows})==73250
    assert Condition('square',0,1,80,'FORWARD') in rows
    assert Condition('hc',20,0,150,'REVERSE') in rows


@pytest.mark.parametrize('scope',['whole','isolated'])
def test_piercing_veto_overrides_positive_optimizer_or_strict_score(scope):
    verdict=dict(strict=dict(passed=True),whole=dict(clashes=[],piercings=[]),isolated=dict(clashes=[],piercings=[]))
    assert passed(verdict)
    verdict[scope]['piercings']=[dict(bond_serials=[1,2],ring_serials=[3,4,5])]
    assert not passed(verdict)


def test_native_independent_intersections_survive_tip_clearance_and_history_replay(tmp_path):
    from backend.core.deformation import deformed_nucleotide_arrays
    from backend.core.constants import BDNA_RISE_PER_BP
    from scripts.study_corner_phase_library import save_input,load_input
    d,recipe=create(Condition('square',0,1,80,'FORWARD'))
    path=tmp_path/'input.json.gz';save_input(path,d);reopened=load_input(path)
    target=np.asarray(recipe['intersection_nm'])
    assert recipe['intersections_bp']==[96,97]
    assert len(reopened.forced_ligations)==2
    for h,station in zip(reopened.helices,recipe['intersections_bp']):
        sites=deformed_nucleotide_arrays(h,reopened)
        i=0
        extrapolated=sites['axis_points'][i]+(station-sites['bp_indices'][i])*BDNA_RISE_PER_BP*sites['axis_tangents'][i]
        np.testing.assert_allclose(extrapolated,target,atol=1e-8,rtol=0)
        assert h.length_bp>=32


def test_candidate_copy_preserves_parent_when_local_atoms_are_changed():
    from backend.core.atomistic import Atom,AtomisticModel
    from experiments.corner_1hb_solver import candidate_copy
    atoms=[Atom(serial=i,name='P',element='P',residue='DT',chain_id='A',seq_num=i+1,
                x=float(i),y=0.,z=0.,strand_id='s',helix_id='h',bp_index=i,direction='FORWARD') for i in range(3)]
    parent=AtomisticModel(atoms,[(0,1),(1,2)],['original'])
    child=candidate_copy(parent,[1])
    child.atoms[1].x=99.;child.bonds.append((0,2));child.warnings.append('trial')
    assert parent.atoms[1].x==1.
    assert parent.bonds==[(0,1),(1,2)] and parent.warnings==['original']
    assert child.atoms[0] is parent.atoms[0]
