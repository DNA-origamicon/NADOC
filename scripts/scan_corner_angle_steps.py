"""Numerical-only native 5-degree scan; no new parts or placement overrides published."""
import json
import os
from pathlib import Path
from hashlib import sha256
import tempfile
from time import perf_counter

import numpy as np


def native_design(angle, along):
    from backend.api import headless_build as hb, state
    from backend.api.routes_corner import CreateCornerRequest, create_corner
    from backend.core.models import Design, LatticeType
    title = f'Square 2x8 - Corner {angle}deg - direction 0 - bp100'
    if along:
        title += ' - along hinge'
    path = Path('workspace/Shared Designs/Corner Studies')/(title+'.nadoc')
    if path.exists():
        raw = path.read_bytes()
        return Design.model_validate_json(raw), {'path':str(path),'sha256':sha256(raw).hexdigest()}
    with hb.scratch_session(LatticeType.SQUARE):
        hb.create_bundle([[r,c] for r in range(8 if along else 2) for c in range(2 if along else 8)],
                         203,lattice=LatticeType.SQUARE,name=title,separate_fresh_extrusions=False)
        hb.add_cluster('Square corner study',[h.id for h in state.get_or_404().helices])
        before, revision = state.copy_for_persist()
        cluster = next(c for c in before.cluster_transforms if c.name=='Square corner study')
        create_corner(CreateCornerRequest(cluster_id=cluster.id,position_bp=100,angle_deg=angle,
            direction_deg=0,expected_design_id=before.id,expected_revision=revision))
        design = state.get_or_404().model_copy(deep=True)
    operations = [getattr(f,'op_kind',None) or f.feature_type for f in design.feature_log]
    assert operations == ['bundle-create','cluster_create','corner']
    return design, {'native_commands':operations,'construction':{'angle_deg':angle,
        'along_hinge':along,'length_bp':203,'position_bp':100,'direction_deg':0},
        'design_sha256':sha256(design.model_dump_json().encode()).hexdigest(),
        'feature_log_sha256':sha256(json.dumps([f.model_dump(mode='json') for f in design.feature_log],sort_keys=True).encode()).hexdigest()}


def compare_pair(a,b):
    from experiments.corner_endpoint_templates import compare_endpoints
    match = compare_endpoints(a['anchor'],b['anchor'])
    row = {'helix_labels':a['labels'],'tips_changed':a['tips']!=b['tips'],
           'inserts_changed':a['inserts']!=b['inserts'],
           'from_tips':a['tips'],'to_tips':b['tips'],
           'from_inserts':a['inserts'],'to_inserts':b['inserts'],
           'anchor_max_nm':None,'phase_deg':None,'fit_rmsd_nm':None,'fit_max_nm':None}
    if match:
        row.update(anchor_max_nm=match['max_nm'],phase_deg=match['phase_error_deg'])
        if a['fit'][0]==b['fit'][0]:
            delta=a['fit'][1]@match['rotation']+match['translation']-b['fit'][1]
            distances=np.linalg.norm(delta,axis=1)
            row.update(fit_rmsd_nm=float(np.sqrt(np.mean(distances**2))),fit_max_nm=float(distances.max()))
    return row


def summarize(rows):
    compatible=[r['fit_rmsd_nm'] for r in rows if r['fit_rmsd_nm'] is not None]
    return {'pairs':len(rows),'tips_changed':sum(r['tips_changed'] for r in rows),
        'inserts_changed':sum(r['inserts_changed'] for r in rows),
        'either_discrete_change':sum(r['tips_changed'] or r['inserts_changed'] for r in rows),
        'fit_comparable':len(compatible),
        'fit_rmsd_median_nm':float(np.median(compatible)) if compatible else None,
        'fit_rmsd_max_nm':max(compatible) if compatible else None,
        'fit_rmsd_gt_0_1':sum(v>.1 for v in compatible),
        'fit_rmsd_gt_0_2':sum(v>.2 for v in compatible),
        'anchor_max_nm':max((r['anchor_max_nm'] for r in rows if r['anchor_max_nm'] is not None),default=None)}


def run():
    from backend.core.atomistic import build_atomistic_model
    from backend.core.atomistic_validation import _find_clashes
    from backend.core.ring_piercing import piercing_report
    from backend.api.corner_fit_review import implementation_digest
    from experiments.corner_endpoint_templates import NativeEndpointIndex
    from scripts.cluster_corner_angles import fitted_cloud
    root=Path('.development-artifacts/corner-angle-5deg');root.mkdir(parents=True,exist_ok=True)
    files=[Path(__file__),Path('scripts/cluster_corner_angles.py'),Path('experiments/corner_endpoint_templates.py')]
    implementation={str(p):sha256(p.read_bytes()).hexdigest() for p in files}
    provider=implementation_digest()
    cases={}; manifest=[]; failures=[]; coordinates={}
    for angle in range(45,91,5):
        for along in (False,True):
            name=f'{angle}-'+('hinge' if along else 'depth');start=perf_counter()
            try:
                design,source=native_design(angle,along)
                before=design.model_dump_json()
                model=build_atomistic_model(design)
                index=NativeEndpointIndex(design,model);pairs={}
                for pair in index.pairs:
                    label=index.labels[pair[0]]
                    anchor=index.candidates(pair,max_retreat=0)[0]
                    fit=fitted_cloud(index,pair,anchor,model)
                    # Canonical order by source side, not UUID or ligation order.
                    links=sorted(index.pairs[pair],key=lambda l:pair.index(l.three_prime_helix_id))
                    pairs[label]={'anchor':anchor,'fit':fit,'labels':[index.labels[h] for h in pair],
                        'tips':[(l.three_prime_bp,l.five_prime_bp) for l in links],
                        'inserts':[l.extra_bases for l in links]}
                    coordinates[f'{name}-{label}-anchors']=anchor.xyz
                    coordinates[f'{name}-{label}-fit']=fit[1]
                assert len(pairs)==16
                xyz=np.array([(a.x,a.y,a.z) for a in model.atoms]);finite=np.isfinite(xyz).all(axis=1)
                screening={'finite':bool(finite.all()),'severe_contacts':_find_clashes(xyz,finite,model.bonds,.08,100),
                           'ring_piercing':piercing_report(design,model=model,max_report=100)}
                assert design.model_dump_json()==before
                cases[name]=pairs
                manifest.append({'case':name,'angle':angle,'along_hinge':along,'source':source,
                    'screening':screening,'seconds':perf_counter()-start,
                    'numeric_atom_keys':{str(k):{'anchors':p['anchor'].keys,'fit':p['fit'][0]} for k,p in pairs.items()}})
                print(name,'indexed',round(perf_counter()-start,2),'s',flush=True)
            except Exception as error:
                failures.append({'case':name,'error_type':type(error).__name__,'error':str(error)})
                print(name,'FAILED',type(error).__name__,str(error),flush=True)
            (root/'progress.json').write_text(json.dumps({'completed':[r['case'] for r in manifest],'failures':failures},indent=2))
    transitions=[]; repeat_variation=[]
    for along in (False,True):
        orientation='hinge' if along else 'depth'
        for angle in range(45,90,5):
            a,b=f'{angle}-{orientation}',f'{angle+5}-{orientation}'
            if a not in cases or b not in cases:
                continue
            rows=[compare_pair(cases[a][k],cases[b][k]) for k in sorted(cases[a])]
            result={'from_angle':angle,'to_angle':angle+5,'orientation':orientation,'summary':summarize(rows),'pairs':rows}
            transitions.append(result);print(a,'to',b,result['summary'],flush=True)
    # Same-angle hinge repeats establish the existing fit variability floor.
    for angle in range(45,91,5):
        name=f'{angle}-hinge'
        if name not in cases:
            continue
        rows=[]
        for slot in range(4):
            for i in range(4):
                for j in range(i):
                    rows.append(compare_pair(cases[name][slot+4*i],cases[name][slot+4*j]))
        repeat_variation.append({'angle':angle,'summary':summarize(rows)})
    assert provider==implementation_digest()
    assert implementation=={str(p):sha256(p.read_bytes()).hexdigest() for p in files}
    for row in manifest:
        source=row['source']
        if 'path' in source:
            assert sha256(Path(source['path']).read_bytes()).hexdigest()==source['sha256']
    result={'implementation':implementation,'provider':provider,'cases':manifest,'failures':failures,
        'transitions':transitions,'hinge_repeat_variation':repeat_variation,
        'limitations':['Single bp100 phase, square lattice, native unknown sequences, 203 bp starting helices.',
            'Numerical observations only; no new part publication or replacement coordinates.',
            'Fit RMSD excludes different insert/atom topology; missing values are not zero.',
            'Discrete topology changes and continuous fit differences are separate; thresholds are descriptive.',
            'Native local solver variability and changed environments can mimic angle sensitivity.']}
    (root/'scan.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    np.savez_compressed(root/'numeric-clouds.npz',**coordinates)
    print('RESULT',root/'scan.json',flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-angle-scan-') as scratch:
        os.environ['NADOC_WORKSPACE']=str(Path(scratch)/'workspace')
        os.environ['NADOC_DISPLAY_CACHE_DIR']=str(Path(scratch)/'display')
        os.environ['NADOC_DISABLE_SESSION_CACHE']='1'
        run()
    assert not Path(scratch).exists()
