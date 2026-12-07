"""Fixed phosphate atoms behind canonical tips must participate in clearance."""
import numpy as np
import pytest

from experiments.corner_1hb_clearance_inputs import Condition, create


@pytest.mark.parametrize('angle,incoming,outgoing', [(120,5,0),(150,5,7)])
def test_retained_fixed_atoms_clear_plane_and_replay(tmp_path,angle,incoming,outgoing):
    from backend.core.atomistic import build_atomistic_model,VDW_RADIUS,DEFAULT_VDW_RADIUS
    from backend.core.corner_seam_closure import ComponentClosure
    from experiments.corner_1hb_solver import ReferenceIndex,subset
    from experiments.corner_lookup import fit_atoms
    from scripts.study_corner_phase_library import save_input,load_input
    from scripts.benchmark_corner_warm_start import clear,coordinates
    design,recipe=create(Condition('hc',incoming,outgoing,angle,'FORWARD'))
    path=tmp_path/'recorded-input.json.gz';save_input(path,design);design=load_input(path)
    clear();model=build_atomistic_model(design)
    index=ReferenceIndex(design,model);pair=next(iter(index.pairs));anchor=index.candidates(pair,max_retreat=0)[0]
    _,fit_ids=fit_atoms(index,pair,anchor,model)
    ids=sorted(set(fit_ids)|{a.serial for a in model.atoms
        if any((a.helix_id,a.bp_index,a.direction)==(getattr(link,role+'_helix_id'),getattr(link,role+'_bp'),getattr(link,role+'_direction').value)
               for link in index.links for role in ('three_prime','five_prime'))})
    problem=ComponentClosure(subset(model,ids));moving={ids[i] for i in problem.movable}
    theta=np.deg2rad(angle);normal=np.array([np.sin(theta),0,1+np.cos(theta)]);normal/=np.linalg.norm(normal)
    center=np.array(recipe['intersection_nm']);xyz=coordinates(model)
    for atom in model.atoms:
        if atom.serial in moving:continue
        side=recipe['arm_helix_ids'].index(atom.helix_id)
        distance=float((xyz[atom.serial]-center)@normal)
        radius=VDW_RADIUS.get(atom.element,DEFAULT_VDW_RADIUS)
        assert distance+radius<=1e-8 if side==0 else distance-radius>=-1e-8
    assert recipe['duplex_bp_per_arm']==32
    assert recipe['intersections_bp']==[84+incoming,84+outgoing]
    for strand in design.strands:
        for domain in strand.domains:assert abs(domain.end_bp-domain.start_bp)+1==32
