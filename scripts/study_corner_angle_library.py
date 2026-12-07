"""Isolated 15-degree angle campaign with local and whole-bundle vetoes."""
import argparse
from dataclasses import asdict, replace
import gzip
from importlib.metadata import distributions
import json
from pathlib import Path
import shutil
import tarfile
from time import perf_counter

import numpy as np

from backend.api.corner_preview import evaluate_corner_preview
from backend.core.atomistic import AtomisticModel, build_atomistic_model
from experiments.corner_endpoint_templates import NativeEndpointIndex
from experiments.corner_lookup import lookup_screen
from scripts.benchmark_corner_warm_start import LABEL, clear, compare, coordinates, digest, screen, write
from scripts.study_corner_phase_library import MemoryLookup, bases, entries, load_input, save_input


def audit(design, model):
    """Isolate complete reciprocal seams and terminal residues; also scan all atoms."""
    index = NativeEndpointIndex(design, model)
    templates = []
    for pair, links in index.pairs.items():
        link_ids = {link.id for link in links}
        selected = {a.serial for a in model.atoms if a.crossover_id in link_ids}
        for link in links:
            for role in ('three_prime', 'five_prime'):
                key = tuple(getattr(link, role + suffix) for suffix in ('_helix_id', '_bp', '_direction'))
                selected.update(a.serial for a in index.residues[key])
        ids = sorted(selected)
        remap = {s:i for i,s in enumerate(ids)}
        local = AtomisticModel([replace(model.atoms[s], serial=i) for i,s in enumerate(ids)],
            [(remap[a], remap[b]) for a,b in model.bonds if a in remap and b in remap])
        defects = screen(local)
        for kind, fields in [('clashes', ['serials']), ('piercings', ['bond_serials', 'ring_serials'])]:
            for hit in defects[kind]:
                for field in fields:
                    hit[field] = [ids[s] for s in hit[field]]
        templates.append(dict(helix_labels=[index.labels[h] for h in pair], atom_serials=ids,
                              passed=not defects['clashes'] and not defects['piercings'], **defects))
    whole = screen(model)
    sets = [set(t['atom_serials']) for t in templates]
    for kind, fields in [('clashes', ['serials']), ('piercings', ['bond_serials', 'ring_serials'])]:
        for hit in whole[kind]:
            ids = {s for field in fields for s in hit[field]}
            touched = [i for i, selection in enumerate(sets) if ids & selection]
            hit['template_indices'] = touched
            hit['within_one_template'] = any(ids <= selection for selection in sets)
            hit['between_strands'] = len({model.atoms[s].strand_id for s in ids}) > 1
    strict = lookup_screen(design, model)
    return dict(templates=templates, whole=whole, strict=strict,
                passed=strict['passed'] and all(t['passed'] for t in templates))


def prepare(root, angles):
    assert shutil.disk_usage(root.parent).free > 5 * 1024**3
    root.mkdir(exist_ok=False)
    manifest = dict(label=LABEL, grant='A/B testing authorized',
        grant_context='Expanded HC 6HB/platform and square donor families: 21/32 cut phases, stored angles and bend directions; isolated transfer/repair with whole-bundle checks.',
        request='Expand to other angles at 15deg increments; check individual templates and other strands in larger cross-sections.',
        angles=angles, direction_deg=0, status='preparing', cases={},
        recipe=['Recorded native Extrude/Cluster/Corner; reopened independent feature replay.',
                'Native small and large solves; no repair or relaxed thresholds.',
                'Audit complete paired-strand templates separately and complete models, including all inter-strand interactions.',
                'Transfer qualified small templates first, fill missing classes with qualified large donor templates, minimizers disabled.',
                'Compare native large and mixed candidate: exact fixed coordinates and topology; full defects and per-site bond/displacement deltas.',
                'Independent rerun from hashed inputs; exact arrays and diagnostics.'],
        limits='45–90 degree library range, direction0 only; no production promotion; 0.08nm severe-contact gate is not a van der Waals qualification.')
    paths = sorted(Path('backend').rglob('*.py')) + sorted(Path('experiments').glob('*.py')) + [Path(__file__), Path('scripts/study_corner_phase_library.py'), Path('scripts/benchmark_corner_warm_start.py')]
    manifest['code_sha256'] = {str(p):digest(p.read_bytes()) for p in paths}
    write(root/'manifest.json', manifest)
    with tarfile.open(root/'implementation.tar.gz', 'w:gz') as archive:
        for p in paths:
            archive.add(p, arcname=str(p))
    (root/'dependencies.txt').write_text('\n'.join(sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())))
    base = bases()
    for angle in angles:
        for family, period, start in [('hc',21,84), ('square',32,100)]:
            for position in range(start, start+period):
                name = f'{family}-{angle}-{position}'
                spec = dict(family=family, angle=angle, position=position, period=period, inputs={})
                for size in ('small','large'):
                    source = base[family if size=='small' else family+'-large']
                    before = source.model_dump_json()
                    owner = next(c for c in source.cluster_transforms if set(c.helix_ids)=={h.id for h in source.helices})
                    _, design = evaluate_corner_preview(source, dict(cluster_id=owner.id,position_bp=position,angle_deg=angle,direction_deg=0))
                    assert source.model_dump_json()==before
                    path = root/f'{name}-{size}-input.json.gz'
                    save_input(path, design)
                    spec['inputs'][size] = dict(path=path.name, sha256=digest(path.read_bytes()))
                manifest['cases'][name] = spec
        print(f'Prepared angle {angle}', flush=True)
    manifest['status']='prepared'
    write(root/'manifest.json',manifest)


def evaluate(root, name, spec, replay):
    models, designs, audits, times, arrays = {}, {}, {}, {}, {}
    for size, item in spec['inputs'].items():
        path=root/item['path']; assert digest(path.read_bytes())==item['sha256']
        design=load_input(path); before=design.model_dump_json(); clear(); start=perf_counter()
        model=build_atomistic_model(design); times[size]=perf_counter()-start
        assert before==design.model_dump_json()
        models[size]=model; designs[size]=design; audits[size]=audit(design,model)
        arrays[size]=coordinates(model)
    row=dict(name=name, native=audits, build_seconds=times, transfer={'status':'rejected-donor'})
    if all(a['passed'] for a in audits.values()):
        small,_=entries(designs['small'],models['small'],name+'-small',spec['period'])
        large,_=entries(designs['large'],models['large'],name+'-large',spec['period'])
        lookup=MemoryLookup([*small,*large],False)
        before=designs['large'].model_dump_json(); start=perf_counter()
        candidate=lookup.build(designs['large']); times['lookup']=perf_counter()-start
        assert designs['large'].model_dump_json()==before
        verdict=audit(designs['large'],candidate)
        detail=compare(designs['large'],models['large'],candidate)
        row['transfer']=dict(status='pass' if verdict['passed'] else 'invalid', audit=verdict,
            matches=lookup.events, small_templates_used=sum(e['template'] in {r['id'] for r in small} for e in lookup.events),comparison=detail)
        arrays['mixed']=coordinates(candidate)
    if replay:
        old=json.loads((root/f'{name}-report.json').read_text())
        assert {k:v for k,v in row.items() if k!='build_seconds'}=={k:v for k,v in old.items() if k!='build_seconds'},name
        with np.load(root/f'{name}-coordinates.npz') as saved:
            assert set(saved.files)==set(arrays)
            for key,value in arrays.items():
                np.testing.assert_array_equal(value,saved[key])
    else:
        write(root/f'{name}-report.json',row)
        np.savez_compressed(root/f'{name}-coordinates.npz',**arrays)
        for size,model in models.items():
            with gzip.open(root/f'{name}-{size}-atoms.json.gz','wt') as stream:
                json.dump(dict(label=LABEL,atoms=[asdict(a) for a in model.atoms],bonds=model.bonds),stream)
    return dict(name=name, native={k:v['passed'] for k,v in audits.items()}, transfer=row['transfer']['status'], replay=replay)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path('.development-artifacts/corner-angle-library-20261130'))
    parser.add_argument('--prepare',action='store_true');parser.add_argument('--replay',action='store_true')
    parser.add_argument('--angles',type=int,nargs='+',default=[45,60,75,90]);args=parser.parse_args()
    if args.prepare:
        prepare(args.root,args.angles)
    manifest=json.loads((args.root/'manifest.json').read_text())
    for path,sha in manifest['code_sha256'].items():
        assert digest(Path(path).read_bytes())==sha,path
    rows=[]
    for name,spec in manifest['cases'].items():
        if not args.replay and (args.root/f'{name}-report.json').exists():
            continue
        row=evaluate(args.root,name,spec,args.replay); rows.append(row)
        print(json.dumps(row),flush=True)
    write(args.root/('replay.json' if args.replay else 'summary.json'),dict(label=LABEL,rows=rows,exact_replay=args.replay))


if __name__=='__main__':
    main()
