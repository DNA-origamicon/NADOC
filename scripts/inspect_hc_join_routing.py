"""Read-only replay and attribution of an existing HC Join routing history.

Uses only the recorded native commands and current production atom provider.
No alternative geometry, authored candidate, changed input or simulation job.
Temporary caches are isolated and removed; only compact numeric evidence remains.
"""
import argparse
import ast
from collections import Counter, defaultdict
from contextlib import contextmanager
import hashlib
import inspect
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter


@contextmanager
def observe_routing(events):
    """Observe actual rejection branches without reimplementing routing rules."""
    from backend.api.crud import _place_auto_crossovers
    source, start = inspect.getsourcelines(_place_auto_crossovers)
    branches = {}
    for node in ast.walk(ast.parse(''.join(source))):
        if isinstance(node, ast.If):
            for child in node.body:
                if isinstance(child, ast.Continue):
                    branches[start + child.lineno - 1] = ast.unparse(node.test)
    code = _place_auto_crossovers.__code__
    def trace(frame, event, arg):
        if frame.f_code is not code:
            return None
        if event == 'line' and frame.f_lineno in branches:
            v = frame.f_locals
            if 'hid_a' in v and 'hid_b' in v:
                events.append(dict(pair=sorted([v['hid_a'], v['hid_b']]), bp=v['bp'],
                                   reason=branches[frame.f_lineno]))
        return trace
    prior = sys.gettrace()
    try:
        sys.settrace(trace)
        yield
    finally:
        sys.settrace(prior)


def topology(design):
    from backend.core.models import StrandType
    from backend.api.routes_assign_sequences import _locked_and_overhang_staple_ids
    from backend.core.crossover_positions import build_strand_ranges, slot_covered
    locked, _ = _locked_and_overhang_staple_ids(design)
    staples = [s for s in design.active_strands() if s.strand_type == StrandType.STAPLE]
    ranges = build_strand_ranges(design.copy_with(strands=staples))
    staple_xo = [x for x in design.crossovers if all(slot_covered(ranges, h.helix_id, h.index, h.strand.value)
                                                   for h in [x.half_a, x.half_b])]
    return dict(strands=len(design.strands), scaffolds=sum(s.strand_type == StrandType.SCAFFOLD for s in design.active_strands()),
        staples=len(staples), staple_crossovers=len(staple_xo), crossovers=len(design.crossovers),
        locked_staples=len(locked), locked_staple_bp=sum(abs(d.end_bp-d.start_bp)+1
            for s in staples if s.id in locked for d in s.domains),
        sequences=Counter(s.sequence is not None for s in design.active_strands()))


def geometry(design):
    import numpy as np
    from unittest.mock import patch
    from backend.core import scaffold_corner_preservation as preservation
    from backend.core.atomistic import build_atomistic_model
    from backend.core.corner_scaffold_policy import native_corner_links
    from backend.core.scaffold_corner_preservation import source_key, _donor, membership, identity
    from scripts.benchmark_corner_warm_start import clear, screen
    clear()
    started = perf_counter()
    observed = []
    native_copy, native_safe = preservation._copy_matching, preservation._safe
    def observe_copy(*args, **kwargs):
        result = native_copy(*args, **kwargs)
        observed.append(dict(operation='copy_matching', restored_atoms=len(result)))
        return result
    def observe_safe(*args, **kwargs):
        result = native_safe(*args, **kwargs)
        observed.append(dict(operation='whole_model_guard', passed=bool(result)))
        return result
    # Transparent observation: same native functions, arguments and results.
    with patch.object(preservation, '_copy_matching', observe_copy), patch.object(preservation, '_safe', observe_safe):
        model = build_atomistic_model(design, _corner_runtime_cache=False)
    seconds = perf_counter()-started
    defects = screen(model)
    labels = {h.id: h.label if h.label is not None else i for i, h in enumerate(design.helices)}
    seam_ids = {f.id for f in native_corner_links(design)}
    strands = {s.id: s.strand_type.value for s in design.strands}
    def atom(i):
        a = model.atoms[i]
        return dict(serial=i, helix=labels.get(a.helix_id), bp=a.bp_index,
                    name=a.name, residue=a.residue, direction=str(a.direction),
                    strand_type=strands.get(a.strand_id), corner=a.crossover_id in seam_ids,
                    crossover_id=a.crossover_id, insert_index=a.extra_base_k,
                    xyz_nm=[a.x, a.y, a.z])
    clashes = [{**c, 'atoms': [atom(i) for i in c['serials']]} for c in defects['clashes']]
    piercings = [{**p, 'bond_atoms': [atom(i) for i in p['bond_serials']],
                  'ring_atoms': [atom(i) for i in p['ring_serials']]} for p in defects['piercings']]
    match = Counter()
    key = source_key(design)
    if key:
        donor = _donor(design, key)
        for link, ids, movable in membership(design, model):
            prior = donor.get(link.id)
            if prior is None or prior[0] != link:
                match['link_mismatch'] += 1
                continue
            _, points, old_movable = prior
            keys = {identity(model.atoms[i]) for i in ids}
            if keys != points.keys():
                # Drop only chemical residue/name to establish whether the
                # same sites now carry different base chemistry; no transfer.
                site = lambda k: (k[0], k[1], k[2], k[4], k[5], k[6], k[7])
                match['chemistry_mismatch' if {site(k) for k in keys} == {site(k) for k in points}
                      else 'site_mismatch'] += 1
                continue
            if {identity(model.atoms[i]) for i in movable} != old_movable:
                match['movable_mismatch'] += 1
                continue
            delta = [np.linalg.norm(np.array(points[identity(model.atoms[i])]) -
                        [model.atoms[i].x, model.atoms[i].y, model.atoms[i].z]) for i in ids-movable]
            match['anchors_match' if delta and max(delta) <= 1e-9 else 'anchor_mismatch'] += 1
    examples = []
    cases = []
    if clashes:
        cases.append(('phosphate-contact', min(clashes, key=lambda c:c['distance_nm'])['serials']))
    if piercings:
        cases.append(('corner-piercing', sorted(set(piercings[0]['bond_serials']+piercings[0]['ring_serials']))))
    for name, ids in cases:
        selected = set(ids)
        for _ in range(2):
            previous = set(selected)
            selected.update(j for i,j in model.bonds if i in previous)
            selected.update(i for i,j in model.bonds if j in previous)
        # Keep the diagnostic view local even when the backbone graph is long.
        center = np.mean([[model.atoms[i].x, model.atoms[i].y, model.atoms[i].z] for i in ids], axis=0)
        selected = {i for i in selected if np.linalg.norm(np.array([model.atoms[i].x,model.atoms[i].y,model.atoms[i].z])-center)<.65}
        examples.append(dict(name=name, implicated=ids, atoms=[atom(i) for i in sorted(selected)],
                             bonds=[(i,j) for i,j in model.bonds if i in selected and j in selected]))
    return dict(build_seconds=seconds, atoms=len(model.atoms), clashes=len(clashes), piercings=len(piercings),
        corner_clashes=sum(any(a['corner'] for a in c['atoms']) for c in clashes),
        clash_atom_pairs=Counter('/'.join(sorted(a['name'] for a in c['atoms'])) for c in clashes),
        clashes_detail=clashes, piercings_detail=piercings, preservation_matches=match,
        preservation_observation=observed, examples=examples)


def inspect_source(path, output, current_only=False):
    from backend.core.models import Design
    from backend.core.part_history_proof import root_design, command_rows, AUTHORING_FIELDS, authoring_value
    from backend.core.scaffold_corner_preservation import prefix_before
    from backend.api.part_proof_commands import execute
    raw = path.read_bytes()
    source = Design.model_validate_json(raw)
    result = dict(source=str(path), sha256=hashlib.sha256(raw).hexdigest(),
        method='Recorded native command replay; unchanged production atoms; observation-only routing trace.',
        commands=list(command_rows(source, 100000)), stages={}, routing_rejections=[])
    output.write_text(json.dumps(result, indent=2)+'\n')
    if current_only:
        result['stages']['current-manual'] = dict(topology=topology(source), geometry=geometry(source))
        result['source_unchanged'] = path.read_bytes() == raw
        output.write_text(json.dumps(result, indent=2)+'\n')
        assert result['source_unchanged']
        print('Current native inspection complete', flush=True)
        return result
    rebuilt = root_design(source.recipe_root, input_sources=source.input_sources)
    rows = list(command_rows(source, 100000))
    stages = {}
    for index, (fid, kind, params) in enumerate(rows):
        prefix = prefix_before(source, fid)
        rebuilt = rebuilt.copy_with(feature_log=prefix.feature_log, feature_log_cursor=-1, feature_log_sub_cursor=None)
        with observe_routing(result['routing_rejections']):
            rebuilt = execute(kind, rebuilt, params)
        next_prefix = prefix_before(source, rows[index+1][0]) if index+1 < len(rows) else source
        rebuilt = rebuilt.copy_with(feature_log=next_prefix.feature_log, feature_log_cursor=-1, feature_log_sub_cursor=None)
        if kind in ('cluster-join', 'auto-scaffold-seamed', 'full-autostaple') or index == len(rows)-1:
            name = kind if index != len(rows)-1 else 'current-manual'
            stages[name] = rebuilt.model_copy(deep=True)
            row = dict(topology=topology(rebuilt), geometry=geometry(rebuilt))
            result['stages'][name] = row
            output.write_text(json.dumps(result, indent=2)+'\n')
            print(name, row['topology'], {k:v for k,v in row['geometry'].items() if not k.endswith('detail')}, flush=True)
    if source.document_history:
        from backend.core.document_operations import apply_metadata
        rebuilt = apply_metadata(source, rebuilt)
    result['replay_mismatches'] = sorted(k for k in AUTHORING_FIELDS if authoring_value(source,k) != authoring_value(rebuilt,k))
    automatic = stages['full-autostaple']
    prior_ids = {x.id for x in automatic.crossovers}
    labels = {h.id:h.label if h.label is not None else i for i,h in enumerate(source.helices)}
    reasons = defaultdict(Counter)
    for event in result['routing_rejections']:
        reasons[tuple(event['pair']), event['bp']][event['reason']] += 1
    result['manual_crossovers_added'] = [dict(id=x.id, helices=[labels[x.half_a.helix_id],labels[x.half_b.helix_id]],
        bp=x.half_a.index, directions=[x.half_a.strand.value,x.half_b.strand.value],
        auto_rejections=reasons[tuple(sorted([x.half_a.helix_id,x.half_b.helix_id])),x.half_a.index])
        for x in source.crossovers if x.id not in prior_ids]
    result['source_unchanged'] = path.read_bytes() == raw
    output.write_text(json.dumps(result, indent=2)+'\n')
    assert not result['replay_mismatches'], result['replay_mismatches']
    assert result['source_unchanged']
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--current-only', action='store_true')
    args = p.parse_args()
    if args.output.exists():
        p.error('Use a fresh output path')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    from scripts.run_deformation_history_e2e import storage_parent
    scratch = None
    try:
        with tempfile.TemporaryDirectory(prefix='nadoc-hc-routing-', dir=storage_parent()) as scratch:
            os.environ.update(NADOC_WORKSPACE=scratch+'/workspace', NADOC_DISPLAY_CACHE_DIR=scratch+'/display',
                NADOC_DISABLE_SESSION_CACHE='1', NADOC_CORNER_WORKER='1')
            inspect_source(args.source, args.output, args.current_only)
    finally:
        if args.output.exists():
            result=json.loads(args.output.read_text())
            result['scratch_removed']=scratch is None or not Path(scratch).exists()
            args.output.write_text(json.dumps(result,indent=2)+'\n')


if __name__ == '__main__':
    main()
