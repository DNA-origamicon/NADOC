"""Resolve representative fixed-atom collisions to native atom identities."""
import json
import os
from pathlib import Path
import tempfile
from scripts.study_corner_1hb_neighbor_interpolation import load


def main():
    root=Path('.development-artifacts/corner-1hb-neighbor-full-v1')
    rows=json.loads(Path('.development-artifacts/corner-1hb-completed-failure-assessment.json').read_text())['rows']
    examples=[next(r for r in rows if r['fixed_only_clashes']),next(r for r in rows if r['fixed_only_piercings'])]
    result=[]
    for row in examples:
        name=row['name'];design,model,report,_,_=load(root/'inputs'/name)
        trial=next(t for t in report['trials'] if t['tag']==row['best_tag']);moving=set(report['movable_atom_serials'])
        recipe=json.loads((root/'inputs'/name/'recipe.json').read_text())['construction']
        def atom_info(serial):
            a=model.atoms[serial];h=next(h for h in design.helices if h.id==a.helix_id)
            arm=recipe['arm_helix_ids'].index(h.id)
            return dict(serial=serial,arm='incoming' if arm==0 else 'outgoing',name=a.name,bp=a.bp_index,
                        relative_to_retained_tip_bp=a.bp_index-recipe['retained_tips_bp'][arm],direction=a.direction,
                        excluded_from_clearance=a.name in ('P','OP1','OP2',"O3'","O5'"),movable=serial in moving)
        clashes=[dict(**hit,atoms=[atom_info(i) for i in hit['serials']]) for hit in trial['audit']['whole']['clashes'] if moving.isdisjoint(hit['serials'])]
        result.append(dict(name=name,clashes=clashes,recipe=recipe))
    (root/'fixed-defect-examples.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-fixed-review-') as cache:
        os.environ['NADOC_DISPLAY_CACHE_DIR']=cache;main()
