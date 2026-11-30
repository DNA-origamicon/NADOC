"""Author and inspect a native routed 6HB corner, then publish after bond review.

The pending structure remains in memory. No snapshot or private authoring step
is written; publication uses the normal guard and independent process replay.
"""
import json
from pathlib import Path
from time import monotonic
from unittest.mock import patch

ROOT = Path('.development-artifacts/corner-scaffold/review')
TARGET = Path('workspace/Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg - scaffold routed.nadoc')


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection
    import numpy as np
    from backend.api import headless_build as hb, state
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.cluster_join import _geometry
    from backend.core.topology_integrity import forced_edge
    from backend.core.atomistic import build_atomistic_model
    from backend.core.models import Design
    from experiments.honeycomb_corner_sources import source
    from scripts.agent_bond_review import bond_report
    from scripts.agent_structure_guard import publish, audit
    from scripts.audit_corner_routing import metrics

    ROOT.mkdir(parents=True, exist_ok=True)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        raise FileExistsError(TARGET)
    with patch('backend.api.crud._design_response_with_geometry', return_value={}), patch(
        'backend.api.routes_scaffold_routing._design_response_with_geometry', return_value={}
    ):
        before = source(60, 0)
        with hb.scratch_session(before.lattice_type):
            state.set_design(before.model_copy(deep=True))
            start = monotonic()
            hb.auto_scaffold()
            seconds = monotonic() - start
            design = state.get_or_404().model_copy(deep=True)
        proof = assess_part_history(design, execute=execute, dependencies=dependencies)
        assert proof['status'] == 'verified', proof
    old, new = _geometry(before), _geometry(design)
    max_delta = max(float(np.linalg.norm(old[k][0] - new[k][0])) for fl in before.forced_ligations for k in forced_edge(fl))
    assert max_delta < 1e-8, max_delta
    labels = {h.id: h.label if h.label is not None else i for i,h in enumerate(design.helices)}
    census = {'frames': [f.model_dump(mode='json') for f in design.lattice_frames],
              'junctions': [{'from': [labels[fl.three_prime_helix_id], fl.three_prime_bp, fl.three_prime_direction.value],
                             'to': [labels[fl.five_prime_helix_id], fl.five_prime_bp, fl.five_prime_direction.value],
                             'insert_bases': len(fl.extra_bases or '')} for fl in design.forced_ligations]}
    (ROOT/'junction-census.json').write_text(json.dumps(census, indent=2))
    report = bond_report(design)
    (ROOT/'bond-report.json').write_text(json.dumps(report, indent=2))
    summary = {'seconds': seconds, 'metrics': metrics(design, before), 'replay': proof,
               'max_corner_anchor_displacement_nm': max_delta, 'crossovers': len(design.crossovers),
               'forced_ligations': len(design.forced_ligations),
               'clusters': [c.model_dump(mode='json') for c in design.cluster_transforms]}
    (ROOT/'routing.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary), flush=True)
    print('Building native molecular view', flush=True)
    model = build_atomistic_model(design)
    xyz = np.array([(a.x,a.y,a.z) for a in model.atoms])
    seam_ids = {fl.id for fl in design.forced_ligations}
    fig = plt.figure(figsize=(14,6), layout='constrained')
    for panel, zoom in enumerate((False, True), 1):
        ax = fig.add_subplot(1,2,panel,projection='3d')
        segments, colors = [], []
        for i,j in model.bonds:
            a,b = model.atoms[i], model.atoms[j]
            seam = a.crossover_id in seam_ids or b.crossover_id in seam_ids
            if zoom and not seam:
                continue
            if not zoom and not seam and a.name != "O5'" and b.name != "O5'":
                continue
            segments.append(xyz[[i,j]])
            colors.append('#db6030' if seam else '#476eaa')
        ax.add_collection3d(Line3DCollection(segments, colors=colors, linewidths=.6))
        pts = np.concatenate(segments)
        lo,hi = pts.min(0),pts.max(0)
        center,span = (lo+hi)/2,max(hi-lo)*.55
        ax.set(xlim=(center[0]-span,center[0]+span),ylim=(center[1]-span,center[1]+span),zlim=(center[2]-span,center[2]+span),title='Native routed 6HB' if not zoom else 'Unchanged native Corner bridges')
        ax.set_box_aspect((1,1,1)); ax.view_init(elev=24,azim=-60)
    fig.savefig(ROOT/'native-view.png', dpi=150); plt.close(fig)
    print('Review bond-report.json and native-view.png; enter publish after writing exact receipt.', flush=True)
    if input().strip() != 'publish':
        raise RuntimeError('No publication requested')
    result = publish(design, TARGET, bond_review=ROOT/'receipt.json')
    reopened = Design.model_validate_json(TARGET.read_text())
    result['reopened_audit'] = audit(reopened, bond_review=ROOT/'receipt.json')
    (ROOT/'publication.json').write_text(json.dumps(result,indent=2))
    print('PUBLISHED AND INDEPENDENTLY REPLAYED', TARGET, flush=True)


if __name__ == '__main__':
    main()
