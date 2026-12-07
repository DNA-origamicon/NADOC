"""Verify both native Autoscaffold modes on every successfully applied HC panel case.

Inputs are the original recorded construction processes, replayed from empty
native roots. No captured/import roots or new part files are written. Each mode
starts from the same joined input and records its real public routing command.
Run serially under scripts/validation_guard.sh; the shared panel runner provides
fresh workers, bounded scratch, source fingerprints and failure-safe cleanup.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import benchmark_join_honeycomb as base  # noqa: E402

INPUTS = (ROOT / '.development-artifacts/join-honeycomb-panel',
          ROOT / '.development-artifacts/join-honeycomb-length')


def panel():
    cases = []
    for folder in INPUTS:
        for row in json.loads((folder / 'results.json').read_text()):
            if row['status'] != 'applied':
                continue
            process = folder / row['case']['id'] / 'process.json.gz'
            cases.append({**row['case'], 'process_input': str(process),
                          'process_sha256': hashlib.sha256(process.read_bytes()).hexdigest(),
                          'expected_authoring_sha256': row['applied_audit']['authoring_fingerprint']})
    assert len(cases) == 38 and len({c['id'] for c in cases}) == len(cases)
    return cases


def code_state():
    hashes = base.code_state()['files']
    hashes[str(Path(__file__).relative_to(ROOT))] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return dict(sha256=hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(), files=hashes)


def replay_join(case):
    """Re-execute the saved commands, retaining their actual upstream feature rows."""
    from backend.api.part_proof_commands import execute
    from backend.core.models import Design
    from backend.core.part_history_proof import command_rows, root_design, digest, AUTHORING_FIELDS

    path = Path(case['process_input'])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == case['process_sha256']
    process = json.loads(gzip.decompress(path.read_bytes()))['applied']
    recorded = Design.model_validate(process)
    design = root_design(recorded.recipe_root)
    prefix = []
    for entry in recorded.feature_log:
        one = recorded.copy_with(feature_log=[entry])
        for _, kind, params in command_rows(one, 4000):
            design = execute(kind, design, params)
        prefix.append(entry)
        design = design.copy_with(feature_log=list(prefix), feature_log_cursor=-1)
    actual = digest(design.model_dump(mode='json', include=AUTHORING_FIELDS))
    if actual != case['expected_authoring_sha256']:
        raise AssertionError(f'Original Join authoring fingerprint changed: {actual}')
    return Design.model_validate_json(design.model_dump_json())


def routing_checks(before, after, mode):
    from backend.core.corner_scaffold_policy import unpaired_interior_crossovers, corner_routing_version
    from backend.core.crossover_positions import scaffold_seam_positions
    from backend.core.scaffold_invariants import scaffold_routing_invariants, _staple_coverage, _staple_clearance
    from backend.core.scaffold_safety import _has_backbone_edge
    from backend.core.sequences import domain_bp_range
    from backend.core.topology_integrity import domain_order_errors, occupancy_errors, junction_errors, forced_edge, slot, half_slot

    def occupied(d):
        return Counter(slot(dm.helix_id, bp, dm.direction) for strand in d.strands
                       if not strand.is_reference for dm in strand.domains for bp in domain_bp_range(dm))

    scaffolds = [s for s in after.scaffolds() if not s.is_reference]
    coverage = {dm.helix_id for s in scaffolds for dm in s.domains}
    seams = scaffold_seam_positions(after)
    seam_keys = {(hid, bp) for hid, bps in seams.items() for bp in bps}
    # Resolve scaffold transitions from authored traversal, independently of the
    # grid-parity shortcut used by some older invariant helpers.
    realized = {(slot(a.helix_id, a.end_bp, a.direction), slot(b.helix_id, b.start_bp, b.direction))
                for s in scaffolds for a, b in zip(s.domains, s.domains[1:])}
    staples = _staple_coverage(after)
    clearance = []
    for xo in after.crossovers:
        a, b = half_slot(xo.half_a), half_slot(xo.half_b)
        if (a, b) not in realized and (b, a) not in realized:
            continue
        for hid, bp, _ in (a, b):
            if (hid, bp) not in seam_keys and _staple_clearance(bp, staples.get(hid, [])) < 3:
                clearance.append((hid, bp))
    with corner_routing_version(after.feature_log[-1].params['corner_routing']):
        interior = unpaired_interior_crossovers(after)
    return dict(
        scaffold_count=len(scaffolds), covered_helices=len(coverage), total_helices=len(after.helices),
        missing_occupied_sites=sum((occupied(before) - occupied(after)).values()),
        added_occupied_sites=sum((occupied(after) - occupied(before)).values()),
        coverage_complete=coverage == {h.id for h in before.helices},
        forced_records_preserved=before.forced_ligations == after.forced_ligations,
        forced_edges_preserved=all(_has_backbone_edge(after, forced_edge(link)) for link in before.forced_ligations),
        staples_preserved=[s for s in before.strands if not s.is_scaffold] == [s for s in after.strands if not s.is_scaffold],
        poses_preserved=before.cluster_transforms == after.cluster_transforms,
        domain_errors=domain_order_errors(after), occupancy_errors=occupancy_errors(after), junction_errors=junction_errors(after),
        invariant_errors=scaffold_routing_invariants(after, require_seams=mode == 'seamed'),
        end_clearance_errors=clearance, unpaired_interior_crossovers=interior,
        seam_mode_correct=bool(seams) == (mode == 'seamed'), seam_sites=sum(len(v) for v in seams.values()),
    )


def worker(case, folder):
    from backend.api import headless_build as hb, state
    from backend.api.doc_context import _skip_geometry
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.models import Design, LatticeType
    from backend.core.part_history_contract import assess_part_history
    from backend.api.part_corner_join_commands import geometry_report
    from backend.core import join_scaffold_router

    result = dict(case=case, status='running', modes={}, timings={}, errors=[])
    processes = {}
    started = time.perf_counter()
    def checkpoint(stage):
        base.dump(folder / 'checkpoint.json', dict(stage=stage, elapsed_seconds=time.perf_counter()-started))
        base.dump(folder / 'result.json', result)
    token = _skip_geometry.set(True)
    try:
        with hb.scratch_session(LatticeType.HONEYCOMB):
            checkpoint('replay-joined-input')
            before = replay_join(case)
            result['timings']['input_replay_seconds'] = time.perf_counter() - started
            for mode in ('seamed', 'seamless'):
                state.load_design(before.model_copy(deep=True))
                snapshot = state.get_or_404().model_dump_json()
                checkpoint(mode)
                start = time.perf_counter()
                row = result['modes'][mode] = {'solver_calls': []}
                native_milp = join_scaffold_router.milp
                def observe_solver(*args, **kwargs):
                    began = time.perf_counter()
                    solved = native_milp(*args, **kwargs)
                    row['solver_calls'].append(dict(
                        seconds=time.perf_counter()-began, status=solved.status, message=solved.message,
                        variables=len(args[0]), constraints=kwargs['constraints'].A.shape[0],
                        incumbent=solved.x is not None, nodes=getattr(solved, 'mip_node_count', None),
                        gap=getattr(solved, 'mip_gap', None)))
                    return solved
                join_scaffold_router.milp = observe_solver
                try:
                    after = hb.auto_scaffold(seamless=mode == 'seamless')
                    row['routing_seconds'] = time.perf_counter()-start
                    processes[mode] = base.history(after)
                    row['checks'] = routing_checks(before, after, mode)
                    c = row['checks']
                    bad = c['scaffold_count'] != 1 or c['missing_occupied_sites'] or any(
                        not c[k] for k in ('coverage_complete', 'forced_records_preserved', 'forced_edges_preserved',
                                          'staples_preserved', 'poses_preserved', 'seam_mode_correct')) or any(
                        c[k] for k in ('domain_errors', 'occupancy_errors', 'junction_errors', 'invariant_errors',
                                       'end_clearance_errors', 'unpaired_interior_crossovers'))
                    row['status'] = 'invalid' if bad else 'passed'
                    checkpoint(mode + '-geometry')
                    start = time.perf_counter()
                    host = next(c for c in after.cluster_transforms if c.name == 'Crossbar')
                    stem = next(c for c in after.cluster_transforms if c.name == 'Stem')
                    row['geometry'] = geometry_report(after, {f.id for f in before.forced_ligations},
                        set(stem.helix_ids), set(host.helix_ids),
                        added_crossover_ids={x.id for x in after.crossovers}-{x.id for x in before.crossovers})
                    row['geometry_seconds'] = time.perf_counter()-start
                    geometry = row['geometry']
                    if geometry['join_clashes'] or geometry['other_contacts'] or geometry['ring_piercings'] or geometry['max_seam_bond_nm'] > .2:
                        row['status'] = 'geometry-failed'
                    checkpoint(mode + '-replay')
                    start = time.perf_counter()
                    from backend.core.scaffold_corner_preservation import clear_cache
                    clear_cache()  # independent replay must regenerate its donor
                    reopened = Design.model_validate_json(after.model_dump_json())
                    row['audit'] = assess_part_history(reopened, execute=execute, dependencies=dependencies)
                    row['replay_seconds'] = time.perf_counter()-start
                    if row['audit']['status'] != 'verified':
                        row['status'] = 'replay-failed'
                except Exception as exc:
                    row.update(status='rejected', error=str(getattr(exc, 'detail', exc)),
                               exception_type=type(exc).__name__, original_retained=state.get_or_404().model_dump_json() == snapshot)
                    row.setdefault('routing_seconds', time.perf_counter()-start)
                finally:
                    join_scaffold_router.milp = native_milp
            result['status'] = 'passed' if all(r.get('status') == 'passed' for r in result['modes'].values()) else 'routing-failure'
    except Exception as exc:
        result.update(status='exception', errors=[str(exc)], exception_type=type(exc).__name__)
        traceback.print_exc()
    finally:
        _skip_geometry.reset(token)
        result['timings']['worker_total_seconds'] = time.perf_counter()-started
        with gzip.open(folder / 'process.json.gz', 'wt') as stream:
            json.dump(processes, stream)
        checkpoint('complete')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/join-honeycomb-routing'))
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--timeout', type=float, default=300)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.list:
        print(json.dumps(panel(), indent=2))
    elif args.worker:
        worker(json.loads((args.worker / 'case.json').read_text()), args.worker)
    else:
        base.run(args, cases=panel(), worker_script=Path(__file__).resolve(), fingerprint=code_state)


if __name__ == '__main__':
    main()
