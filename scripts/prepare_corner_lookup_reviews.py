"""Record, save/reopen and independently replay the inspectable lookup comparisons."""
import gzip
import json
import os
from pathlib import Path
import tempfile


def prepare():
    from backend.api.corner_fit_review import ReviewCommand,record_review,replay_review
    from backend.core.models import Design
    from scripts.benchmark_corner_lookup import build_source
    root=Path('.development-artifacts/corner-lookup')
    repaired=json.loads(gzip.decompress((root/'donors/85-depth-repair.json.gz').read_bytes()))
    cases=[('lookup-2hb',build_source(1,2,60)),
           ('lookup-85',Design.model_validate(repaired['current_design'])),
           ('lookup-85-contact',build_source(4,4,85))]
    for name,source in cases:
        review=record_review(source,ReviewCommand(profile='exact-lookup-v1'))
        with tempfile.NamedTemporaryFile(dir=root,prefix='.pending-',delete=False) as stream:
            pending=Path(stream.name)
            stream.write(gzip.compress(json.dumps(review,allow_nan=False).encode()))
        try:
            reopened=json.loads(gzip.decompress(pending.read_bytes()))
            receipt=replay_review(reopened)
            reopened['independent_replay']=receipt
            pending.write_bytes(gzip.compress(json.dumps(reopened,allow_nan=False).encode()))
            pending.replace(root/(name+'.json.gz'))
        finally:
            pending.unlink(missing_ok=True)
        print(name,json.dumps({'replay':receipt['status'],'timing':review['timing'],
             'current_piercings':review['current']['diagnostics']['piercing']['n_pierced'],
             'candidate_piercings':review['candidate']['diagnostics']['piercing']['n_pierced']}),flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='nadoc-lookup-reviews-') as scratch:
        os.environ['NADOC_WORKSPACE']=str(Path(scratch)/'workspace')
        os.environ['NADOC_DISPLAY_CACHE_DIR']=str(Path(scratch)/'display')
        os.environ['NADOC_DISABLE_SESSION_CACHE']='1'
        prepare()
    assert not Path(scratch).exists()
