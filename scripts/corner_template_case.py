"""One isolated case worker; invoked by run_corner_template_campaign."""
import argparse
from contextlib import ExitStack
from dataclasses import asdict
import gzip
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np

from backend.api.corner_preview import evaluate_corner_preview
from backend.core.atomistic import build_atomistic_model
from backend.core.corner_seam_clashes import find_clashes
from experiments.corner_campaign_io import LABEL, read, write, seal, verify_files
from experiments.corner_campaign_repair import repair
from scripts import benchmark_corner_warm_start as benchmark
from scripts import study_corner_angle_library as study
from scripts.benchmark_corner_warm_start import coordinates, clear, compare
from scripts.run_corner_angle_campaign_fast import cached_piercings, cached_screen
from scripts.study_corner_phase_library import MemoryLookup, entries, load_input, save_input


def make_corner(base, spec):
    before = base.model_dump_json()
    owner = next(c for c in base.cluster_transforms if set(c.helix_ids)=={h.id for h in base.helices})
    try:
        _, design = evaluate_corner_preview(base, dict(cluster_id=owner.id, position_bp=spec['position'],
            angle_deg=spec['angle'], direction_deg=spec['direction']))
        return design, None
    except ValueError as error:
        # Known geometric preflight rejection, not an optimizer/software failure.
        if not str(error).startswith('Each helix must cross the corner plane exactly once;'):
            raise
        return None, str(error)
    finally:
        assert base.model_dump_json() == before


def prepare(root, spec):
    folder = root/'cases'/spec['name']; folder.mkdir(parents=True, exist_ok=True)
    if (folder/'inputs.json').exists():
        verify_files(folder, read(folder/'inputs.json')['files']); return
    rejected = {}
    for size in ('small','large'):
        path = folder/f'{size}-input.json.gz'
        if path.exists():
            load_input(path); continue
        base = load_input(root/'bases'/f'{spec["family"]}-{size}.json.gz')
        design, reason = make_corner(base, spec)
        if reason:
            rejected[size] = dict(status='input-rejected', reason=reason, source_unchanged=True)
            continue
        temporary = path.with_suffix('.tmp')
        save_input(temporary, design); temporary.replace(path)
    write(folder/'input-rejections.json', dict(label=LABEL, spec=spec, rejected=rejected))
    seal(folder, 'inputs.json', [folder/'input-rejections.json', *sorted(folder.glob('*-input.json.gz'))], spec=spec)


def extract(design, model, name, period):
    xyz = coordinates(model)
    with patch('scripts.study_corner_phase_library.coordinates', return_value=xyz):
        library, phases = entries(design, model, name, period)
    for entry, phase in zip(library, phases):
        entry['source']['phase_keys'] = phase
    return library, phases


def evaluate(root, spec, replay=False):
    config = read(root/'manifest.json'); folder = root/'cases'/spec['name']
    verify_files(folder, read(folder/'inputs.json')['files'])
    rejected = read(folder/'input-rejections.json')['rejected']
    if replay:
        for size, rejection in rejected.items():
            base = load_input(root/'bases'/f'{spec["family"]}-{size}.json.gz')
            design, reason = make_corner(base, spec)
            assert design is None and reason == rejection['reason']
    designs = {s:load_input(folder/f'{s}-input.json.gz') for s in ('small','large') if s not in rejected}
    before = {s:d.model_dump_json() for s,d in designs.items()}
    arrays, timings, results, native, best = {}, {}, {}, {}, {}
    results.update(rejected)
    trial_dir = folder/'trials'; trial_dir.mkdir(exist_ok=True)
    generated_trials = []

    def capture(stage):
        def record(name, row, ids, xyz, seconds):
            key = f'{stage}-{name}'; path = trial_dir/(key+'.json')
            row = dict(label=LABEL, **row)
            timings[key] = seconds
            # Sparse coordinates relative to the stage baseline retain every
            # failed trial without duplicating the entire large cross-section.
            if replay:
                assert read(path) == json.loads(json.dumps(row)), key
                with np.load(trial_dir/(key+'.npz')) as saved:
                    np.testing.assert_array_equal(saved['ids'], ids)
                    np.testing.assert_array_equal(saved['xyz'], xyz)
            else:
                np.savez_compressed(trial_dir/(key+'.npz'), ids=ids, xyz=xyz)
                write(path, row)
                write(folder/'progress.json', dict(stage=stage, trial=name,
                    clashes=len(row['audit']['whole']['clashes']), piercings=len(row['audit']['whole']['piercings'])))
            generated_trials.extend([path,trial_dir/(key+'.npz')])
        return record

    for size, design in designs.items():
        clear(); start = perf_counter(); model = build_atomistic_model(design)
        timings[size+'-native'] = perf_counter()-start
        native[size] = model; arrays[size+'-native'] = coordinates(model)
        results[size] = dict(native=study.audit(design,model))
    # Native failures must be repaired too; do not discard the case at admission.
    native_library = []
    for size, model in native.items():
        if results[size]['native']['passed']:
            native_library.extend(extract(designs[size],model,spec['name']+'-'+size+'-native',spec['period'])[0])
    library = list(native_library)
    for number, (size, design) in enumerate(designs.items()):
        start = perf_counter()
        best[size], result = repair(design,native[size],MemoryLookup(library,False),config['budget'],
                                   config['seed']+number,capture(size))
        timings[size+'-repair-end-to-end'] = perf_counter()-start
        results[size]['repair'] = result
        arrays[size+'-final'] = coordinates(best[size])
        results[size]['comparison'] = compare(design,native[size],best[size])
        if result['final']['passed'] and result['status'] != 'already-pass':
            library.extend(extract(design,best[size],spec['name']+'-'+size+'-repaired',spec['period'])[0])
    # Maintain deterministic small-before-large precedence, regardless of repair.
    library.sort(key=lambda e: '-small-' not in e['id'])
    lookup = MemoryLookup(library,False)
    results['mixed'] = dict(status='lookup-miss', reason='No qualified donor placements')
    mixed = None
    if 'large' not in designs:
        results['mixed'] = dict(status='input-rejected', reason=rejected['large']['reason'])
    if library and 'large' in designs:
        try:
            start = perf_counter(); mixed = lookup.build(designs['large'])
            timings['mixed-build'] = perf_counter()-start
        except ValueError as error:
            if not str(error).startswith('LOOKUP_MISS:'):
                raise
            results['mixed'] = dict(status='lookup-miss', reason=str(error), matches=lookup.events)
    if mixed is not None:
        arrays['mixed-baseline'] = coordinates(mixed)
        start = perf_counter()
        final, result = repair(designs['large'],mixed,lookup,config['budget'],config['seed']+2,capture('mixed'))
        timings['mixed-repair-end-to-end'] = perf_counter()-start
        results['mixed'] = dict(status='pass' if result['final']['passed'] else 'unresolved',
            repair=result, matches=lookup.events, comparison=compare(designs['large'],mixed,final))
        arrays['mixed-final'] = coordinates(final)
        if result['final']['passed']:
            library.extend(extract(designs['large'],final,spec['name']+'-mixed-final',spec['period'])[0])
    assert all(d.model_dump_json() == before[s] for s,d in designs.items())
    # Numeric table includes donor grouping, chemistry/phase/strand keys and exact
    # endpoint clouds. It is NOT a universal two-parameter production table.
    table, clouds = [], {}
    for entry in library:
        key = entry['id']
        table.append(dict(case=key, source=dict(entry['source'], **spec),
            numeric_atom_keys={'0':dict(anchors=entry['anchor'].keys, fit=entry['fit_keys'])}))
        clouds[key+'-0-anchors'] = entry['anchor'].xyz
        clouds[key+'-0-fit'] = entry['xyz']
    report = dict(label=LABEL,spec=spec,results=results,source_unchanged=True,
        qualified_placements=len(library),table_restriction='Whole-target screening required; validity limited to recorded donor contexts.')
    header = dict(schema='nadoc.corner-numeric-table.v1',label=LABEL,cases=table)
    if replay:
        assert read(folder/'report.json') == json.loads(json.dumps(report))
        assert read(folder/'scan.json') == json.loads(json.dumps(header))
        for filename, values in [('coordinates.npz',arrays),('numeric-clouds.npz',clouds)]:
            with np.load(folder/filename) as saved:
                assert set(saved.files) == set(values)
                for key,value in values.items(): np.testing.assert_array_equal(saved[key],value)
        from experiments.corner_lookup_fast import FastLookup
        reopened = FastLookup(root=folder, donors=folder/'no-donors')
        assert len(reopened.entries) == len(library)
        for old, new in zip(library, reopened.entries):
            assert old['fit_keys'] == new['fit_keys'] and old['anchor'].keys == new['anchor'].keys
            np.testing.assert_array_equal(old['xyz'],new['xyz'])
            np.testing.assert_array_equal(old['anchor'].xyz,new['anchor'].xyz)
        expected = read(folder/'evaluated.json')['files']
        assert {str(p.relative_to(folder)) for p in generated_trials} == {p for p in expected if p.startswith('trials/')}
        write(folder/'replay.json',dict(label=LABEL,exact=True,trial_files=len(generated_trials),
                                     native_rebuilt=True,all_trials_rebuilt=True,verdicts_and_tables_exact=True))
    else:
        write(folder/'report.json',report); write(folder/'timings.json',timings); write(folder/'scan.json',header)
        np.savez_compressed(folder/'coordinates.npz',**arrays)
        np.savez_compressed(folder/'numeric-clouds.npz',**clouds)
        for size, model in native.items():
            with gzip.open(folder/f'{size}-atoms.json.gz','wt') as stream:
                stream.write(json.dumps(dict(label=LABEL,atoms=[asdict(a) for a in model.atoms],bonds=model.bonds)))
        files = [folder/n for n in ['report.json','timings.json','scan.json','coordinates.npz','numeric-clouds.npz']+[size+'-atoms.json.gz' for size in native]]
        files += render_review(folder, report, arrays, native)
        seal(folder,'evaluated.json',files+generated_trials)



def render_review(folder, report, arrays, native):
    """Shared-frame evidence generated without a browser or agent interaction."""
    from html import escape
    from scripts.render_corner_warm_start import plot
    body = [f'<h1>{escape(report["spec"]["name"])}</h1>', f'<p><b>{LABEL}</b></p>',
            '<p>Cyan: stage baseline; pink: final attempt; gray: displacement. Identical frames and axes. '
            'Screening passes do not imply optimizer convergence or physical stability. '
            'Exact atoms/rings and per-junction deltas are in the report; all failed trial records are retained.</p>',
            '<p><a href="report.json">Report</a> · <a href="timings.json">Timings</a> · '
            '<a href="inputs.json">Input provenance</a> · <a href="replay.json">Independent replay</a></p>']
    files = []
    for stage in ('small','large','mixed'):
        result = report['results'][stage]
        if 'repair' not in result:
            body.append(f'<p>{stage}: {escape(result["status"])}</p>'); continue
        repair_result = result['repair']; baseline = stage+('-baseline' if stage=='mixed' else '-native')
        model = native['large' if stage=='mixed' else stage]
        positions = [arrays[baseline],arrays[stage+'-final']]
        old, new = repair_result['initial']['whole'], repair_result['final']['whole']
        body.append(f'<h2>{stage}: {repair_result["status"]}</h2><p>'
                    f'Clashes {len(old["clashes"])} → {len(new["clashes"])}; '
                    f'piercings {len(old["piercings"])} → {len(new["piercings"])}.</p>')
        hits = [None] + old['piercings'][:2] + new['piercings'][:2]
        for i, hit in enumerate(hits):
            path=folder/f'{stage}-review-{i}.png'
            plot(path,positions,model.bonds,[asdict(a) for a in model.atoms],
                 f'{report["spec"]["name"]}: {stage} — {repair_result["status"]}',hit=hit,
                 titles=['Stage baseline','Final attempt','Displacement overlay'])
            files.append(path); body.append(f'<img src="{path.name}">')
    path=folder/'review.html'
    path.write_text('<!doctype html><meta charset="utf-8"><title>Corner campaign case</title>'
                   '<style>body{font:16px system-ui;max-width:1400px;margin:30px auto}img{width:100%}</style>'+ '\n'.join(body))
    return [*files,path]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path); parser.add_argument('case'); parser.add_argument('mode',choices=['prepare','evaluate','replay'])
    args = parser.parse_args(); manifest = read(args.root/'manifest.json')
    verify_files(Path('.'),manifest['implementation']); verify_files(args.root,manifest['inputs'])
    spec = next(s for s in manifest['cases'] if s['name']==args.case)
    if args.mode == 'prepare':
        prepare(args.root,spec); return
    with ExitStack() as stack:
        stack.enter_context(patch('backend.core.atomistic_validation._find_clashes',find_clashes))
        stack.enter_context(patch('backend.core.ring_piercing.model_piercings',cached_piercings))
        stack.enter_context(patch.object(study,'screen',cached_screen))
        stack.enter_context(patch.object(benchmark,'screen',cached_screen))
        if args.mode == 'replay':
            verify_files(args.root/'cases'/args.case,read(args.root/'cases'/args.case/'evaluated.json')['files'])
        evaluate(args.root,spec,args.mode=='replay')


if __name__ == '__main__':
    main()
