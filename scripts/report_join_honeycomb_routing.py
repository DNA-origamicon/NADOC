"""Publish compact routing measurements, exclusions and reproducible case inputs."""
import argparse
import csv
import json
from pathlib import Path
import statistics


def compact(row):
    result = {key: row[key] for key in ('case', 'status', 'timings', 'code_unchanged') if key in row}
    result['modes'] = {}
    for name, mode in row.get('modes', {}).items():
        mode = dict(mode)
        if 'audit' in mode:
            mode['audit'] = {key: mode['audit'][key] for key in
                ('status', 'checked_commands', 'recipe_fingerprint', 'authoring_fingerprint', 'issues')}
        result['modes'][name] = mode
    return result


def generate(baseline, guarded, destination):
    before = json.loads((baseline / 'results.json').read_text())
    after = json.loads((guarded / 'results.json').read_text())
    prior = {r['case']['id']: r for r in before}
    assert set(prior) == {r['case']['id'] for r in after} and len(prior) == 38
    exclusions = []
    for name in ('join-honeycomb-panel', 'join-honeycomb-length'):
        for row in json.loads((Path('.development-artifacts') / name / 'results.json').read_text()):
            if row['status'] == 'applied' or row['case'].get('length_control') == 'original':
                continue
            exclusions.append({key: row.get(key) for key in ('case', 'status', 'errors', 'geometry', 'failure')})
    assert len(exclusions) == 28
    raw = destination / 'raw/join-honeycomb-routing-2026-12-05.json'
    raw.parent.mkdir(parents=True, exist_ok=True)
    content = dict(scope='All 38 successfully applied HC Join panel inputs; both native routing modes',
        baseline_metadata=json.loads((baseline / 'metadata.json').read_text()),
        guarded_metadata=json.loads((guarded / 'metadata.json').read_text()),
        baseline=[compact(r) for r in before], guarded=[compact(r) for r in after],
        prior_join_exclusions=exclusions)
    raw.write_text(json.dumps(content, indent=2) + '\n')
    fields = ('case', 'angle_deg', 'attachment_bp', 'depth', 'roll_deg', 'world_rotation_deg',
              'host_bp', 'stem_bp', 'mode', 'status', 'routing_seconds', 'baseline_piercings',
              'scaffolds', 'coverage_helices', 'replay', 'original_retained', 'reason')
    flat = []
    for row in after:
        case = row['case']
        for mode, info in row['modes'].items():
            dimensions = case.get('source_dimensions', {})
            original = prior[case['id']]['modes'][mode]
            flat.append(dict(case=case['id'], angle_deg=case['angle'], attachment_bp=case['bp'],
                depth=case['depth'], roll_deg=case['roll'], world_rotation_deg=case['world_rotation'],
                host_bp=dimensions.get('host_length_bp', 96), stem_bp=dimensions.get('stem_length_bp', 64),
                mode=mode, status=info['status'], routing_seconds=round(info['routing_seconds'], 4),
                baseline_piercings=original.get('geometry', {}).get('ring_piercings'),
                scaffolds=info.get('checks', {}).get('scaffold_count'),
                coverage_helices=info.get('checks', {}).get('covered_helices'),
                replay=info.get('audit', {}).get('status'), original_retained=info.get('original_retained'),
                reason=info.get('error', '')))
    with raw.with_suffix('.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fields, lineterminator='\n')
        writer.writeheader(); writer.writerows(flat)
    seamed = [r for r in flat if r['mode'] == 'seamed']
    passed = [r for r in seamed if r['status'] == 'passed']
    bad = [r for r in seamed if r['status'] != 'passed']
    seamless = [r for r in flat if r['mode'] == 'seamless']
    assert all(r['original_retained'] for r in bad + seamless)
    assert all(r['replay'] == 'verified' and r['scaffolds'] == 1 for r in passed)
    for folder in (baseline, guarded):
        assert all(json.loads(p.read_text())['scratch_removed'] for p in folder.glob('*/cleanup.json'))
    times = [r['routing_seconds'] for r in passed]
    baseline_times = [r['modes']['seamed']['routing_seconds'] for r in before]
    text = [
        '# HC End to side: Seamed and Seamless Autoscaffold', '',
        'December 5, 2026. Both public Autoscaffold commands were exercised independently on all '
        '38 applied joins from the original HC panel and longer-beam controls. Each input was '
        'rebuilt from its actual recorded native commands and matched its original authoring fingerprint. '
        'No native design files were published.', '',
        f'**Seamed: {len(passed)}/38 accepted; {len(bad)}/38 atomically rejected after geometry validation.** '
        'The old route produced one fully covering scaffold in all 38, but eight reconstructions '
        'introduced ring piercings involving existing Join atoms. All baseline routed histories replayed. '
        'Topology/replay success alone therefore did not establish geometric validity.', '',
        '**Seamless: 0/38 accepted.** Every native integer solve reported infeasible, rather than '
        'a timeout or exhausted search. This conclusion is limited to the preserved Join bonds, '
        'end-only crossover rules and existing one-period end-extension bounds. It does not rule out '
        'changed cross-sections, different Join connectivity or a different routing model. Rejections '
        'now distinguish proven infeasibility from bounded searches; where possible they identify '
        'a forced disconnected end loop using the design’s visible helix labels.', '',
        'Accepted results have one scaffold, every original occupied nucleotide and helix, unchanged '
        'Join ligations and their directed bonds, unchanged staples and cluster poses, correct seam '
        'mode, valid domain traversal/occupancy/junctions, at least three-base end-turn clearance, '
        'paired interior crossovers, zero screened clashes and ring piercings, and Join bonds no longer '
        'than 0.200 nm. Saved-model round-trip and independent native history replay pass.', '',
        'New HC End to side routing commands record `join_geometry_validation: 1`. The shared API '
        'and headless command reject invalid final geometry before history or undo state changes. '
        'Older recorded commands keep their original replay behavior. Molecular placement kernels, '
        'locked phases and acceptance thresholds are unchanged.', '',
        f'Baseline topology-only routing: {min(baseline_times):.3f}–{max(baseline_times):.3f} s '
        f'(median {statistics.median(baseline_times):.3f} s). Accepted commands with final atom validation: '
        f'{min(times):.3f}–{max(times):.3f} s (median {statistics.median(times):.3f} s). '
        'Times exclude the separately recorded source rebuild, repeat geometry audit and independent replay. '
        'Workers were serial with one numerical thread; these are individual trials.', '',
        '## All applied Join inputs', '',
        '`long-` IDs retain the original short-beam station; the actual padded-beam attachment '
        'is +63 bp (for example, former bp16 becomes bp79). The CSV uses actual stations.', '',
        '| Case | Seamed result | API time (s) | Seamless time (s) |',
        '|---|---|---:|---:|',
    ]
    for a, b in zip(seamed, seamless):
        result = 'Pass' if a['status'] == 'passed' else f"Reject: {a['baseline_piercings']} ring piercing(s)"
        text.append(f"| {a['case']} | {result} | {a['routing_seconds']:.3f} | {b['routing_seconds']:.3f} |")
    text += ['', 'Every Seamless row is an infeasible end-only route; exact per-case reasons are in the CSV/JSON.', '',
        '## Atom-level failure evidence', '',
        '![Measured native atoms before and after Autoscaffold](figures/join_honeycomb_routing_piercings.png)', '',
        'The 120°/bp48/depth0.5 example moves an existing insert sugar ring through the C6–N1 bond '
        'of helix 3, bp40. The 75°/bp48/depth1 example moves the existing corner O5′–C5′ bond '
        '(helix 2, bp27 insert) through a base ring on helix 30, bp49. These are native before/after '
        'Autoscaffold results, not experimental replacement placements. The user separately authorized '
        'isolated A/B tests of stable fitting order and reuse of previously solved corners. '
        'That authorization does not promote a replacement molecular placement.', '',
        '## Prior Join rejections', '',
        'The other 28 distinct beam configurations already failed Join precheck, finite material '
        'construction or the Join atom screen. They have no valid applied Join on which to run F6. '
        'The 14 repeated short-beam controls in the length study are counted once. Those outcomes '
        'are retained prior evidence, not new Autoscaffold failures. The raw report includes every reason.', '',
        '## Validation', '',
        'Fifteen focused backend tests pass: four graph/error contracts, three native HC acceptance/'
        'atomic-refusal/legacy-replay cases, two unjoined HC six-helix positive controls, two square '
        'Join regressions and four HC Corner routing/replay controls. Both modes work on the '
        'unjoined HC controls; each independent beam receives one scaffold.', '',
        'The isolated Chromium Join/F6 flow passes: native hull selection, Full preview, Join Apply '
        'and replay, Seamless rejection with unchanged input, Seamed success and replay, and the '
        '120° piercing refusal with unchanged history. The routed structure was visually inspected. '
        'Owned workspace/revision/cache/profile/credential artifacts and the review screenshot were '
        'removed and absence verified. This is focused validation, not a broad regression or '
        'simulation-readiness certificate.', '',
        '## Reproduction', '',
        'First reproduce the original panel and length-control native processes using '
        '`scripts/benchmark_join_honeycomb.py` and `scripts/benchmark_join_honeycomb_length.py`. '
        'Then run `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_join_honeycomb_routing.py '
        '--output .development-artifacts/join-honeycomb-routing-new`. The 38-case plan can be listed '
        'with `--list` or narrowed with `--only CASE…`. The worker bound is 300 seconds, including '
        'all atom checks and independent replays. Source changes stop new admissions.', '',
        'Native feature logs, exact input hashes, solver verdicts and per-stage timing remain in '
        '`.development-artifacts/join-honeycomb-routing-baseline/` and '
        '`.development-artifacts/join-honeycomb-routing-guarded/`. Owned scratch directories were '
        'removed after every case. The detailed solver and geometry results do not certify physical '
        'relaxation, arbitrary HC shapes, or alternate Join arrangements.', '',
        '[Raw JSON](raw/join-honeycomb-routing-2026-12-05.json) · '
        '[CSV](raw/join-honeycomb-routing-2026-12-05.csv) · '
        '[Exact native figure atoms](raw/join-honeycomb-routing-native-contacts-2026-12-05.json) · '
        '[Native atom figure PDF](figures/join_honeycomb_routing_piercings.pdf)', '',
    ]
    initial_folder = Path('.development-artifacts/join-honeycomb-routing-initial')
    if (initial_folder / 'results.json').exists():
        initial = json.loads((initial_folder / 'results.json').read_text())
        assert len(initial) == 3 and all(r['code_unchanged'] for r in initial)
        accepted_initial = sum(r['modes']['seamed']['status'] == 'passed' for r in initial)
        text[2:2] = [f'**Total native coverage: 41 distinct applied Join configurations. Seamed: '
            f'{len(passed)+accepted_initial}/41 accepted; '
            f'{41-len(passed)-accepted_initial}/41 safely rejected. Seamless: 0/41 accepted.** '
            'The main matrix below covers the later 38-case panel; the three earlier samples follow. '
            '[The isolated A/B comparison](join_honeycomb_routing_ab.md) tests recovery of the eight '
            'piercing failures without promoting replacement geometry.', '']
        for row in initial:
            assert set(row['modes']) == {'seamed', 'seamless'}
            for mode in row['modes'].values():
                if mode['status'] == 'passed':
                    assert mode['audit']['status'] == 'verified'
                    assert mode['checks']['scaffold_count'] == 1 and mode['checks']['coverage_complete']
                else:
                    assert mode['status'] == 'rejected' and mode['original_retained']
        extra = ['## Three earlier samples outside the later panel', '',
            'The initial nine-sample handoff includes three additional parameter combinations: '
            '90°/depth1, 90°/depth1.5 and 90°/depth1 with a 30° whole-design rotation. '
            'Both routing modes were also tested on these original recorded processes. '
            'This brings native routing coverage to 41 distinct applied Join configurations. '
            'These three are outside the separately authorized 38-case A/B comparison.', '',
            '| Earlier case | Mode | Result | Time (s) |', '|---|---|---|---:|']
        for row in initial:
            for mode, result in row['modes'].items():
                verdict = 'Pass' if result['status'] == 'passed' else result['error']
                extra.append(f"| {row['case']['id']} | {mode} | {verdict} | {result['routing_seconds']:.3f} |")
        extra += ['', 'Reproducer: `bash scripts/validation_guard.sh .venv/bin/python '
                  'scripts/benchmark_hc_routing_initial_samples.py`. The embedded final command state '
                  'supplies only the original replay fingerprint; construction executes every actual '
                  'feature row from its recorded empty root. [Raw results]'
                  '(raw/join-honeycomb-routing-initial-2026-12-05.json).', '']
        text[text.index('## Reproduction'):text.index('## Reproduction')] = extra
        (destination / 'raw/join-honeycomb-routing-initial-2026-12-05.json').write_text(
            json.dumps([compact(row) for row in initial], indent=2)+'\n')
    (destination / 'join_honeycomb_routing.md').write_text('\n'.join(text))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--guarded', type=Path, required=True)
    parser.add_argument('--destination', type=Path, default=Path('docs/performance'))
    args = parser.parse_args()
    generate(args.baseline, args.guarded, args.destination)
