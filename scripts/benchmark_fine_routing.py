"""Isolated native fine-routing latency comparisons; no authored files published.

Run under validation_guard.sh. Source parts are read only; native edits retain
their true feature histories, which are serialized and independently replayed.
"""
import argparse
import cProfile
import gzip
import hashlib
import json
import os
from pathlib import Path
import pstats
import statistics
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, default=str) + '\n')


def selections(design):
    from backend.core.crossover_positions import enumerate_crossovers
    domains = [d for s in design.scaffolds() for d in s.domains if abs(d.end_bp-d.start_bp) > 12]
    domain = max(domains, key=lambda d: abs(d.end_bp-d.start_bp))
    nick = dict(helix_id=domain.helix_id, bp_index=(domain.start_bp+domain.end_bp)//2,
                direction=domain.direction.value)
    candidates = [x for x in enumerate_crossovers(design) if x['crossover_type'] == 'scaffold' and not x['extra_bases']]
    if not candidates:
        return nick, None, None
    selected = candidates[len(candidates)//2]
    xo = next(x for x in design.crossovers if x.id == selected['id'])
    bp = xo.half_a.index
    # Same scaffold bow/nick convention as the cadnano pathview.
    high = {2, 5, 9, 12, 16, 19} if design.lattice_type.value == 'HONEYCOMB' else {0, 3, 5, 8, 11, 13, 16, 19, 21, 24, 27, 29}
    period = 21 if design.lattice_type.value == 'HONEYCOMB' else 32
    lower = bp - int(bp % period in high)
    place = dict(half_a=xo.half_a.model_dump(mode='json'), half_b=xo.half_b.model_dump(mode='json'),
        nick_bp_a=lower + int(xo.half_a.strand.value == 'REVERSE'),
        nick_bp_b=lower + int(xo.half_b.strand.value == 'REVERSE'))
    return nick, xo.id, place


def profile_rows(profile):
    stats = pstats.Stats(profile)
    rows = []
    for (file, line, name), (primitive, calls, own, cumulative, _) in stats.stats.items():
        if '/NADOC/' in file or cumulative > .01:
            rows.append(dict(file=file, line=line, name=name, calls=calls,
                             self_ms=own*1000, cumulative_ms=cumulative*1000))
    return sorted(rows, key=lambda r: r['cumulative_ms'], reverse=True)[:55]


def run_case(name, design, folder, cycles):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.api import crud, state
    from backend.api.doc_context import DocContextMiddleware, set_current_doc, reset_current_doc, _skip_geometry
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design

    doc = '__benchmark_fine_' + name
    token = set_current_doc(doc)
    skip = _skip_geometry.set(True)
    folder.mkdir()
    result = dict(name=name, helices=len(design.helices), nucleotides=sum(abs(d.end_bp-d.start_bp)+1 for s in design.strands for d in s.domains),
                  initial_features=len(design.feature_log), samples=[], profiles={})
    try:
        state.load_design(design)
        nick, xo_id, place = selections(design)
        result['selections'] = dict(nick=nick, crossover_id=xo_id, place=place)
        app = FastAPI()
        app.add_middleware(DocContextMiddleware)
        app.include_router(crud.router, prefix='/api')
        headers = {'X-NADOC-Doc': doc, 'X-NADOC-Skip-Geometry': '1'}
        with TestClient(app) as client:
            for cycle in range(cycles):
                operations = [
                    ('nick', 'POST', '/design/nick', nick),
                    ('ligate', 'POST', '/design/ligate', nick),
                ]
                if xo_id is not None:
                    operations += [
                    ('crossover-delete', 'DELETE', '/design/crossovers/' + xo_id, None),
                    ('crossover-create', 'POST', '/design/crossovers/place', place),
                    ]
                for op, method, path, body in operations:
                    before = state.get_or_404().model_copy(deep=True)
                    start = time.perf_counter()
                    response = client.request(method, '/api'+path, json=body, headers=headers)
                    elapsed = (time.perf_counter()-start)*1000
                    response.raise_for_status()
                    payload = response.json()
                    result['samples'].append(dict(operation=op, cycle=cycle, http_ms=elapsed,
                        bytes=len(response.content), revision=payload['revision']))
                    print(name, cycle, op, round(elapsed, 1), flush=True)
                    if op == 'crossover-create':
                        xo_id = payload['crossover']['id']
                    if cycle == 0:
                        after = state.get_or_404()
                        # Profile a separate native execution with the exact prior
                        # source; no timing sample includes the profiler or replay.
                        state.load_design(before)
                        profile = cProfile.Profile()
                        try:
                            if op == 'nick':
                                profile.runcall(crud.add_nick, crud.NickRequest(**nick))
                            elif op == 'ligate':
                                profile.runcall(crud.ligate_strand, crud.NickRequest(**nick))
                            elif op == 'crossover-delete':
                                profile.runcall(crud.delete_crossover, path.rsplit('/', 1)[-1])
                            else:
                                profile.runcall(crud.place_crossover, crud.PlaceCrossoverRequest(**place))
                        finally:
                            state.load_design(after)
                        result['profiles'][op] = profile_rows(profile)
                    dump(folder/'result.json', result)
        final = state.get_or_404()
        raw = final.model_dump_json()
        (folder/'recorded-process.json.gz').write_bytes(gzip.compress(raw.encode(), mtime=0))
        result['replay'] = assess_part_history(Design.model_validate_json(raw), execute=execute, dependencies=dependencies)
        for op in ('nick', 'ligate', 'crossover-delete', 'crossover-create'):
            samples = [r['http_ms'] for r in result['samples'] if r['operation']==op]
            result.setdefault('summary', {})[op] = (dict(median_ms=statistics.median(samples), max_ms=max(samples))
                if samples else dict(skipped='No ordinary scaffold crossover in this saved state; covered after Seamed Autoscaffold'))
        dump(folder/'result.json', result)
        return result
    finally:
        state.drop_doc(doc)
        _skip_geometry.reset(skip)
        reset_current_doc(token)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cycles', type=int, default=5)
    parser.add_argument('--routed', action='store_true')
    parser.add_argument('--join', type=Path, default=ROOT/'.nadoc-workspace/Join Tests/T-shape_HC1.nadoc')
    parser.add_argument('--control', type=Path, default=ROOT/'workspace/Torsion/Basic Beams/6HB seamless gauge 84 bp.nadoc')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    from scripts.run_deformation_history_e2e import storage_parent
    scratch = None
    manifest = {'inputs': []}
    try:
        with tempfile.TemporaryDirectory(prefix='nadoc-fine-routing-', dir=storage_parent()) as scratch:
            from backend.api.corner_background import shutdown
            try:
                os.environ.update(NADOC_WORKSPACE=scratch, NADOC_DISPLAY_CACHE_DIR=scratch+'/display', NADOC_DISABLE_SESSION_CACHE='1')
                from backend.core.models import Design, LatticeType
                from backend.api import headless_build as hb
                from backend.api.doc_context import _skip_geometry
                source, control = args.join, args.control
                cases = []
                manifest = dict(scratch=scratch, inputs=[], sources_read_only=True)
                for name, path in [('seamless6', control), ('hcjoin', source)]:
                    raw = path.read_bytes()
                    manifest['inputs'].append(dict(name=name, path=str(path.resolve()), sha256=hashlib.sha256(raw).hexdigest()))
                    (args.output/(name+'-input.json.gz')).write_bytes(gzip.compress(raw, mtime=0))
                    cases.append((name, Design.model_validate_json(raw)))
                dump(args.output/'inventory.json', manifest)
                if args.routed:
                    skip = _skip_geometry.set(True)
                    try:
                        with hb.scratch_session(LatticeType.HONEYCOMB):
                            from backend.api import state
                            state.load_design(cases[-1][1].model_copy(deep=True))
                            routed = hb.auto_scaffold()
                            cases.append(('hcjoin-seamed', routed.model_copy(deep=True)))
                    finally:
                        _skip_geometry.reset(skip)
                results = [run_case(name, design, args.output/name, args.cycles) for name, design in cases]
                dump(args.output/'results.json', results)
            finally:
                shutdown()
    finally:
        removed = scratch is None or not Path(scratch).exists()
        unchanged = all(hashlib.sha256(Path(row['path']).read_bytes()).hexdigest() == row['sha256'] for row in manifest['inputs'])
        dump(args.output/'cleanup.json', dict(scratch_removed=removed, sources_unchanged=unchanged))
        assert removed and unchanged

if __name__ == '__main__':
    main()
