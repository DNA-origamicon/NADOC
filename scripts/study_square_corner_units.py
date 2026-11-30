"""Build native square Corner studies and test numerical starts without changing placement."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import os
import tempfile
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--direction', type=int, choices=[0,90], default=0)
    parser.add_argument('--angle', type=int, choices=[45,60,75,90], default=90)
    parser.add_argument('--position', type=int, default=100)
    parser.add_argument('--along-hinge', action='store_true')
    args = parser.parse_args()
    root = Path('.development-artifacts/square-corner-units') / (f'direction-{args.direction}' + ('-hinge' if args.along_hinge else ''))
    if args.angle != 90:
        root = root.parent / f'angle-{args.angle}-{root.name}'
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nadoc-square-units-') as scratch:
        os.environ['NADOC_WORKSPACE'] = str(Path(scratch)/'workspace')
        os.environ['NADOC_DISPLAY_CACHE_DIR'] = str(Path(scratch)/'display')
        os.environ['NADOC_DISABLE_SESSION_CACHE'] = '1'
        study(root, args.direction, args.position, args.along_hinge, args.angle)
    assert not Path(scratch).exists()


def study(root, direction, position, along_hinge, angle=90):
    from backend.api import headless_build as hb, state
    from backend.api.routes_corner import CreateCornerRequest, create_corner
    from backend.core.models import Design, LatticeType
    from experiments.square_corner_units import NumericalStudy
    from scripts.agent_bond_review import bond_report
    from scripts.agent_structure_guard import publish, audit
    from backend.core.atomistic_validation import _find_clashes
    from backend.core.ring_piercing import piercing_report
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection

    title = f'Square 2x8 - Corner {angle}deg - direction {direction} - bp{position}'
    if along_hinge:
        title += ' - along hinge'
    destination = Path('workspace/Shared Designs/Corner Studies')/(title+'.nadoc')
    if destination.exists():
        raise FileExistsError(f'Preserving published design and evidence: {destination}')
    with hb.scratch_session(LatticeType.SQUARE):
        hb.create_bundle([[r,c] for r in range(8 if along_hinge else 2) for c in range(2 if along_hinge else 8)], 203,
            lattice=LatticeType.SQUARE, name=title, separate_fresh_extrusions=False)
        hb.add_cluster('Square corner study', [h.id for h in state.get_or_404().helices])
        before, revision = state.copy_for_persist()
        cluster = next(c for c in before.cluster_transforms if c.name == 'Square corner study')
        start = perf_counter()
        create_corner(CreateCornerRequest(cluster_id=cluster.id, position_bp=position, angle_deg=angle,
            direction_deg=direction, expected_design_id=before.id, expected_revision=revision))
        creation_seconds = perf_counter()-start
        design = state.get_or_404().model_copy(deep=True)
    labels = {h.id:h.label if h.label is not None else i for i,h in enumerate(design.helices)}
    census = {'junctions':[{'from_label':labels[l.three_prime_helix_id],
        'to_label':labels[l.five_prime_helix_id], 'from_bp':l.three_prime_bp,
        'to_bp':l.five_prime_bp, 'insert_bases':len(l.extra_bases)} for l in design.forced_ligations],
        'native_corner_deformations':[d.model_dump(mode='json') for d in design.deformations]}
    (root/'junction-census.json').write_text(json.dumps(census,indent=2))
    numerical = NumericalStudy(design, along_hinge=along_hinge)
    model = numerical.run(design)
    xyz = np.array([[a.x,a.y,a.z] for a in model.atoms])
    report = bond_report(design)
    (root/'bond-report.json').write_text(json.dumps(report,indent=2))
    finite = np.isfinite(xyz).all(axis=1)
    diagnostics = {'severe_contacts': _find_clashes(xyz,finite,model.bonds,.08,100),
        'ring_piercing': piercing_report(design,model=model,max_report=100)}
    summary = {'angle_deg':angle, 'along_hinge':along_hinge, 'direction_deg':direction, 'length_bp':203, 'corner_position_bp':position,
        'creation_seconds':creation_seconds, 'rows':numerical.rows, 'diagnostics':diagnostics,
        'production_geometry_unchanged':True, 'trial_vectors_never_applied':True,
        'limitations':'Single phase and angle. Warm trials are local numeric problems, not assembled candidate geometry or simulation qualification.'}
    (root/'numerics.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
    helices = {h.id:h for h in design.helices}
    links = {l.id:l for l in design.forced_ligations}
    colors = ['#277da8','#f18f01','#43aa8b','#9a4d96']
    fig = plt.figure(figsize=(13,6),layout='constrained')
    for index, zoom in enumerate([False,True]):
        ax = fig.add_subplot(1,2,index+1,projection='3d')
        segments, shades = [], []
        for i,j in model.bonds:
            a,b = model.atoms[i],model.atoms[j]
            seam = a.crossover_id or b.crossover_id
            if zoom and not seam:
                continue
            if not zoom and not seam and a.name != "O5'" and b.name != "O5'":
                continue
            h = helices[links[seam].three_prime_helix_id] if seam else helices.get(a.helix_id)
            if h is None or h.grid_pos is None:
                continue
            segments.append(xyz[[i,j]])
            shades.append(colors[h.grid_pos[0 if along_hinge else 1]//2])
        ax.add_collection3d(Line3DCollection(segments,colors=shades,linewidths=.45 if not zoom else 1.1))
        points = np.concatenate(segments); low, high = points.min(0),points.max(0)
        center=(low+high)/2; span=max(high-low)*.55
        ax.set(xlim=(center[0]-span,center[0]+span),ylim=(center[1]-span,center[1]+span),zlim=(center[2]-span,center[2]+span),xlabel='x (nm)',ylabel='y (nm)',zlabel='z (nm)',title='Native Corner — four 2×2 blocks' if not zoom else 'Native seam bonds')
        ax.set_box_aspect((1,1,1)); ax.view_init(elev=24,azim=-60)
    fig.suptitle(title+' | Blue / orange / green / purple = blocks 1–4')
    fig.savefig(root/'native-inspection.png',dpi=160)
    print(json.dumps({'review_required':report['report']['review_required'],
        'reason_codes':report['report']['reason_codes'], 'rows':len(numerical.rows),
        'visual':str(root/'native-inspection.png'), 'report':str(root/'bond-report.json')}),flush=True)
    receipt = root/'publication-review.json'
    if report['report']['review_required']:
        input('Native model retained in memory. Inspect evidence, write exact review receipt, then press Enter: ')
        if not receipt.exists():
            raise ValueError('DESIGN_BOND_REVIEW_REQUIRED: no inspected receipt')
    result = publish(design,destination,bond_review=receipt if receipt.exists() else None)
    reopened = Design.model_validate_json(destination.read_text())
    verification = audit(reopened,bond_review=receipt if receipt.exists() else None)
    (root/'publication.json').write_text(json.dumps({'publication':result,'reopened_audit':verification,
        'saved_feature_operations':[getattr(f, 'op_kind', None) or f.feature_type for f in reopened.feature_log],
        'sha256':sha256(destination.read_bytes()).hexdigest()},indent=2))
    print('PUBLISHED AND REOPENED: '+str(destination),flush=True)


if __name__ == '__main__':
    main()
