"""Read-only local-intersection coverage audit; no fitting or structure outputs.

Run through scripts/validation_guard.sh uv run python -m scripts.audit_corner_local_intersections.
Replays native commands preceding the first Corner to derive continuous cuts.
"""
import argparse
import gzip
import hashlib
import json
import math
import pickle
import sqlite3
import zlib
from pathlib import Path

from backend.api.corner_guide import corner_guide
from backend.api.part_proof_commands import execute
from backend.core.models import Design
from backend.core.corner_plan import CornerParameters
from backend.core.part_history_proof import command_rows, root_design
from backend.core.atomistic import Atom, AtomisticModel
from backend.library.corner_runtime_store import key_for
from backend.library.corner_preview_library import PreviewLookup
from experiments.corner_endpoint_templates import NativeEndpointIndex, compare_endpoints
from experiments.corner_lookup import fit_atoms


def phase_distance(a, b, period=32):
    return abs((a-b+period/2) % period-period/2)


def intersections(design):
    before = root_design(design.recipe_root, input_sources=design.input_sources)
    for _, kind, params in command_rows(design, 10000):
        if kind == 'corner':
            guide = corner_guide(before, params['cluster_id'], CornerParameters(
                params['position_bp'], params['angle_deg'], params['direction_deg']))
            labels = {h.id: h.label if h.label is not None else i for i,h in enumerate(before.helices)}
            return {labels[c['helix_id']]: c for c in guide['cuts']}, params
        before = execute(kind, before, params)
    raise ValueError('No recorded Corner')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--design', type=Path, default=Path('.nadoc-workspace/corner_sq_testing.nadoc'))
    ap.add_argument('--library', type=Path, default=Path('.development-artifacts/corner-compact-20261202'))
    ap.add_argument('--output', type=Path, default=Path('.development-artifacts/corner-local-intersection-audit/report.json'))
    args = ap.parse_args()
    hashes = {}
    def read(path):
        data = path.read_bytes(); hashes[str(path)] = hashlib.sha256(data).hexdigest(); return data
    design = Design.model_validate_json(read(args.design))
    cuts, params = intersections(design)
    assert design.lattice_type.value == 'SQUARE' and params['angle_deg'] == 80 and params['direction_deg'] == 0, 'This bounded audit covers square 80 degrees / direction 0 only'
    name = 'square-a80.pkl.gz'
    manifest = json.loads(read(args.library/'manifest.json'))
    blob = read(args.library/'partitions'/name)
    assert hashlib.sha256(blob).hexdigest() == manifest['partition_sha256'][name]
    entries = pickle.loads(gzip.decompress(blob))  # local, hash-pinned campaign artifact
    donor_cuts = {}; donors = []
    for e in entries:
        s=e['source']; size='small' if '-small-' in s['review'] else 'large'
        k=(s['name'],size)
        if k not in donor_cuts:
            path=Path(s['cohort'])/'cases'/s['name']/(size+'-input.json.gz')
            d=Design.model_validate(json.loads(gzip.decompress(read(path)))['design'])
            donor_cuts[k], _ = intersections(d)
        c=donor_cuts[k][s['phase_keys']['helix_labels'][0]]
        donors.append((e,c))
    db=Path.home()/'.cache/NADOC/corner-runtime.sqlite3'
    with sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True) as con:
        row=con.execute('SELECT payload FROM models WHERE key=?',(key_for(design),)).fetchone()
    if row is None: raise ValueError('Exact current runtime model missing; audit never triggers a solve')
    hashes['cached_model_payload']=hashlib.sha256(row[0]).hexdigest()
    raw=json.loads(zlib.decompress(row[0]))
    model=AtomisticModel([Atom(**a) for a in raw['atoms']], [tuple(b) for b in raw['bonds']],raw['warnings'])
    index=NativeEndpointIndex(design,model); lookup=PreviewLookup(design,80); rows=[]
    for pair in index.pairs:
        label=index.labels[pair[0]]; cut=cuts[label]; anchor=index.candidates(pair,max_retreat=0)[0]
        keys,_=fit_atoms(index,pair,anchor,model)
        candidates=[]
        for e,c in donors:
            match=compare_endpoints(e['anchor'],anchor) if e['fit_keys']==keys else None
            candidates.append(dict(id=e['id'], incoming_bp=c['incoming_bp'], outgoing_bp=c['outgoing_bp'],
                incoming_phase_delta_bp=phase_distance(c['incoming_bp'],cut['incoming_bp']),
                outgoing_phase_delta_bp=phase_distance(c['outgoing_bp'],cut['outgoing_bp']),
                integer_key_match=math.floor(c['incoming_bp'])%32==math.floor(cut['incoming_bp'])%32,
                endpoint_max_nm=None if match is None else match['max_nm']))
        exact=[c for c in candidates if c['incoming_phase_delta_bp']<1e-7]
        rounded=[c for c in candidates if c['integer_key_match']]
        compatible=[c for c in candidates if c['endpoint_max_nm'] is not None]
        rows.append(dict(helix=label,incoming_bp=cut['incoming_bp'],outgoing_bp=cut['outgoing_bp'],
            incoming_phase=cut['incoming_bp']%32,outgoing_phase=cut['outgoing_bp']%32,
            runtime_hit=bool(lookup.matches(anchor,keys)), exact_local_key_count=len(exact),
            exact_local_geometry_hits=sum(c['endpoint_max_nm'] is not None and c['endpoint_max_nm']<1e-6 for c in exact),
            rounded_key_count=len(rounded),rounded_key_geometry_hits=sum(c['endpoint_max_nm'] is not None and c['endpoint_max_nm']<1e-6 for c in rounded),
            nearest_local=min(candidates,key=lambda c:c['incoming_phase_delta_bp']),
            nearest_compatible=min(compatible,key=lambda c:c['endpoint_max_nm']) if compatible else None))
    for source in ('backend/api/corner_guide.py', 'backend/core/corner_plan.py',
                   'backend/api/part_proof_commands.py', 'backend/api/part_corner_commands.py',
                   'experiments/corner_endpoint_templates.py', 'experiments/corner_lookup.py',
                   'backend/library/corner_preview_library.py'):
        read(Path(source))
    assert hashlib.sha256(args.design.read_bytes()).hexdigest() == hashes[str(args.design)]
    report=dict(scope='Read-only square 80-degree direction-0 audit. No templates placed or refitted; no clash/piercing validation claimed.',
        recipe='Replay recorded commands before first Corner; use native continuous incoming/outgoing guide cuts; compare modulo-32 incoming phase and floor phase; exact ordered endpoint chemistry and proper rigid alignment at 1e-6 nm.',
        input_sha256=hashes, script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        donor_entries=len(donors),donor_cases=len(donor_cuts), rows=rows)
    report['summary']=dict(total=len(rows),runtime_hits=sum(r['runtime_hit'] for r in rows),
        local_key_covered=sum(r['exact_local_key_count']>0 for r in rows),
        local_geometry_covered=sum(r['exact_local_geometry_hits']>0 for r in rows),
        rounded_key_covered=sum(r['rounded_key_count']>0 for r in rows),
        additional_exact_hits=sum(not r['runtime_hit'] and r['exact_local_geometry_hits']>0 for r in rows))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['summary'],indent=2))
    for r in rows:
        if not r['runtime_hit']: print(json.dumps(r))

if __name__=='__main__': main()
