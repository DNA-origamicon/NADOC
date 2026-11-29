"""Prepare independently replayed public review journals as numeric table donors."""
import argparse
import gzip
import json
import os
from pathlib import Path
import tempfile


def prepare(subunits=False):
    from backend.api.corner_fit_review import ReviewCommand, record_review, replay_review
    from scripts.benchmark_corner_lookup import build_source
    from scripts.scan_corner_angle_steps import native_design
    root=Path('.development-artifacts/corner-lookup/donors-subunits' if subunits else '.development-artifacts/corner-lookup/donors')
    root.mkdir(parents=True,exist_ok=True)
    cases=[('85-depth-repair',85,True)]+[(f'{angle}-2x1',angle,False) for angle in range(45,91,5)]
    cases += [(f'{angle}-depth',angle,True) for angle in range(45,91,5) if angle!=85]
    if subunits:
        cases=[(f'{angle}-2x3',angle,(2,3)) for angle in range(45,91,5)]
        cases += [(f'{angle}-3x6',angle,(3,6)) for angle in (50,60)]
    for name,angle,depth in cases:
        path=root/(name+'.json.gz')
        if path.exists():
            print(name,'already prepared',flush=True)
            continue
        print(name,'constructing native source',flush=True)
        source=build_source(*depth,angle) if subunits else native_design(angle,False)[0] if depth else build_source(2,1,angle)
        corner=source.feature_log[-1]
        assert corner.op_kind=='corner' and corner.params['angle_deg']==angle
        assert corner.params['position_bp']==100 and corner.params['direction_deg']==0
        review=record_review(source,ReviewCommand(profile='repair-piercing-v1'))
        if not review['table_screen']['passed']:
            # Retain a complete negative review, but never admit it to the table.
            rejected=root.parent/(name+'-rejected.json.gz')
            rejected.write_bytes(gzip.compress(json.dumps(review,allow_nan=False).encode()))
            print(name,'REJECTED',review['table_screen'],flush=True)
            continue
        raw=gzip.compress(json.dumps(review,allow_nan=False).encode())
        with tempfile.NamedTemporaryFile(dir=root,prefix='.pending-',delete=False) as stream:
            pending=Path(stream.name);stream.write(raw)
        try:
            reopened=json.loads(gzip.decompress(pending.read_bytes()))
            receipt=replay_review(reopened)
            reopened['independent_replay']=receipt
            pending.write_bytes(gzip.compress(json.dumps(reopened,allow_nan=False).encode()))
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)
        print(name,json.dumps({'screen':review['table_screen'],'replay':receipt['status'],
                              'events':review['evaluation_events']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--subunits',action='store_true')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='nadoc-lookup-donors-') as scratch:
        os.environ['NADOC_WORKSPACE']=str(Path(scratch)/'workspace')
        os.environ['NADOC_DISPLAY_CACHE_DIR']=str(Path(scratch)/'display')
        os.environ['NADOC_DISABLE_SESSION_CACHE']='1'
        print('Scratch:',scratch,flush=True)
        prepare(args.subunits)
    assert not Path(scratch).exists()
