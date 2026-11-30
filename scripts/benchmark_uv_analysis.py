"""Read-only 200-frame UV analysis benchmark, including setup and SQLite commits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from backend.core import uv_crosslinking as uv
from backend.core.dcd_fast import read_layout


def drop_pages(paths, selection, compact):
    start = 0
    for path in paths:
        layout = read_layout(path)
        lo, hi = max(0, selection['start']-1-start), min(layout.n_frames, selection['end']-start)
        if lo < hi:
            fd = os.open(path, os.O_RDONLY)
            try:
                offset = layout.header_bytes + lo * layout.frame_bytes
                page = os.sysconf('SC_PAGESIZE')
                begin = offset // page * page
                end = (layout.header_bytes + hi * layout.frame_bytes + page - 1) // page * page
                os.posix_fadvise(fd, begin, end-begin, os.POSIX_FADV_DONTNEED)
            finally:
                os.close(fd)
        start += layout.n_frames
    for path in compact.glob('*.npz'):
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd); os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)


def io():
    return {k:int(v) for k,v in (line.split(':') for line in Path('/proc/self/io').read_text().splitlines())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('job', type=Path); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--frames', type=int, default=200); p.add_argument('--repeats', type=int, default=3)
    args = p.parse_args()
    if not 1 <= args.frames <= 500 or not 1 <= args.repeats <= 5: p.error('bounded frames/repeats required')
    job = json.loads((args.job/'job.json').read_text()); run = args.job/job['package_subdir']
    psf = run/(job['name_stem']+'.psf'); design = args.job/'design.json'
    paths = [run/'output'/(s['name']+'.dcd') for s in job['segments'] if not s.get('skipped')]
    total = sum(read_layout(path).n_frames for path in paths)
    selection = dict(start=max(1,total-args.frames+1),end=total,interval=1)
    sources = [args.job/'job.json', psf, design, *paths]
    def stamps(): return [(str(x),x.stat().st_size,x.stat().st_mtime_ns,x.stat().st_ctime_ns) for x in sources]
    before=stamps()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    report=dict(selection=selection,job_id=job['job_id'],sources=before,measurements=[],max_pair_float_error=0.0)
    reference=None
    with tempfile.TemporaryDirectory(dir=args.output.parent,prefix='uv-benchmark-') as temp:
        root=Path(temp); compact=root/'prefix'
        modes=['full','prefix','compact']
        trials=[('build',True,0)] + [(mode,cold,i) for cold in (True,False) for i in range(args.repeats) for mode in modes[i%3:]+modes[:i%3]]
        for mode,cold,i in trials:
            if cold: drop_pages(paths,selection,compact)
            folder=root/f'{mode}-{cold}-{i}'
            env={'NADOC_MD_PREFIX_CACHE':'1' if mode in ('build','compact') else '0', 'NADOC_MD_PREFIX_CACHE_DIR':str(compact)}
            counters=io(); start=time.perf_counter()
            with patch.dict(os.environ,env):
                result=uv.analyze(psf,paths,design,folder,dict(frame_range=selection),frame_range=selection,reader_mode='full' if mode=='full' else 'auto')
            seconds=time.perf_counter()-start; after=io()
            assert result['complete'] and result['n_sampled_frames']==args.frames
            if reference is None: reference=result
            assert result['sites']==reference['sites']
            assert len(result['pairs'])==len(reference['pairs'])
            for a,b in zip(reference['pairs'],result['pairs']):
                for key in a:
                    if isinstance(a[key],float):
                        np.testing.assert_allclose(a[key],b[key],rtol=1e-10,atol=1e-10)
                        report['max_pair_float_error']=max(report['max_pair_float_error'],abs(a[key]-b[key]))
                    else: assert a[key]==b[key],key
            row=dict(mode=mode,cold=cold,repeat=i,seconds=seconds,sites=len(result['sites']),pairs=len(result['pairs']),read_bytes=after['read_bytes']-counters['read_bytes'],compact_bytes=sum(x.stat().st_size for x in compact.glob('*.npz')))
            report['measurements'].append(row); print(json.dumps(row),flush=True)
        report['medians']={str(cold):{mode:float(np.median([r['seconds'] for r in report['measurements'] if r['cold']==cold and r['mode']==mode])) for mode in modes} for cold in (True,False)}
    report['sources_unchanged']=before==stamps();assert report['sources_unchanged']
    report['code_sha256']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in map(Path,[__file__,'backend/core/uv_crosslinking.py','backend/core/uv_frame_source.py','backend/core/uv_frame_range.py'])}
    args.output.write_text(json.dumps(report,indent=2)+'\n');print(report['medians'])


if __name__=='__main__':main()
