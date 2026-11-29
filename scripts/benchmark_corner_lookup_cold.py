"""Fresh Python-process timings from an existing replayed native review source."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter


def child(fast=False):
    start=perf_counter()
    from backend.core.models import Design
    from experiments.corner_lookup import Lookup,lookup_screen
    from experiments.corner_lookup_fast import FastLookup
    imported=perf_counter()
    source=Design.model_validate_json(sys.stdin.read())
    loaded=perf_counter()
    root=Path('.development-artifacts/corner-lookup/table')
    library=(FastLookup if fast else Lookup)(root=root,donors=root/'no-donors')
    indexed=perf_counter()
    model=library.build(source)
    built=perf_counter()
    report=lookup_screen(source,model)
    done=perf_counter()
    verification=0.
    if fast:
        reference=Lookup(root=root,donors=root/'no-donors').build(source)
        assert model.atoms==reference.atoms and model.bonds==reference.bonds
        verification=perf_counter()-done
    print(json.dumps({'fast_equivalence_experiment':fast,'post_timing_equivalence_check_seconds':verification,
                      'imports_seconds':imported-start,'native_source_decode_seconds':loaded-imported,
                      'table_load_seconds':indexed-loaded,'placement_seconds':built-indexed,
                      'screen_seconds':done-built,'total_seconds':done-start,'screen':report,
                      'input_hashes':library.input_hashes}),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source');parser.add_argument('--child',action='store_true')
    parser.add_argument('--fast',action='store_true')
    args=parser.parse_args()
    if args.child:
        child(args.fast);return
    # Decode the large A/B evidence once in the parent. The cold worker receives
    # only the complete native Design, as an ordinary file/worker load would.
    evidence=json.loads(gzip.decompress(Path(args.source).read_bytes()))
    source=json.dumps(evidence['current_design'])
    rows=[]
    for _ in range(3):
        with tempfile.TemporaryDirectory(prefix='nadoc-lookup-cold-') as scratch:
            env={**os.environ,'NADOC_WORKSPACE':str(Path(scratch)/'workspace'),
                 'NADOC_DISPLAY_CACHE_DIR':str(Path(scratch)/'display'),
                 'NADOC_DISABLE_SESSION_CACHE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}
            start=perf_counter()
            result=subprocess.run([sys.executable,'-m','scripts.benchmark_corner_lookup_cold',args.source,'--child',
                                   *(['--fast'] if args.fast else [])],
                                  input=source,capture_output=True,text=True,env=env,check=True)
            row=json.loads(result.stdout);row['process_wall_seconds']=perf_counter()-start
            rows.append(row);print(json.dumps(row),flush=True)
        assert not Path(scratch).exists()
    output=Path('.development-artifacts/corner-lookup')/(Path(args.source).stem+('-fast-cold.json' if args.fast else '-cold.json'))
    output.write_text(json.dumps({'scope':'Fresh Python process and empty NADOC caches; OS file cache and persisted Numba compilation cache may be warm. Includes native Design decoding from stdin, not the unrelated A/B review payload; excludes native Corner authoring and UI.',
                                  'source':args.source,'runs':rows},indent=2))


if __name__=='__main__':
    main()
