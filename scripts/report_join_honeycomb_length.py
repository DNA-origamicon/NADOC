"""Report the native length-control rerun without modifying molecular models."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'.development-artifacts/join-honeycomb-length'
DEST = ROOT/'docs/performance'


def summarize():
    results = json.loads((SOURCE/'results.json').read_text())
    assert len(results) == 34
    rows = []
    for result in results:
        case = result['case']
        folder = SOURCE/case['id']
        assert result['code_unchanged'] and result['source_audit']['status'] == 'verified'
        assert json.loads((folder/'cleanup.json').read_text())['scratch_removed']
        assert not Path(json.loads((folder/'inventory.json').read_text())['scratch']).exists()
        if result['status'] == 'applied':
            assert result['applied_audit']['status'] == 'verified'
            assert all(result['geometry'][k] == 0 for k in ('join_clashes', 'ring_piercings', 'other_contacts'))
        attempts = (result.get('search') or {}).get('attempts', [])
        rows.append(dict(**case, status=result['status'], timings=result['timings'],
                         geometry=result['geometry'], errors=result['errors'],
                         attempts=len(attempts), search=result.get('search'),
                         replay=result.get('applied_audit', {}).get('status'),
                         intersections=json.loads((folder/'intersections.json').read_text()),
                         process_sha256=hashlib.sha256((folder/'process.json.gz').read_bytes()).hexdigest(),
                         local_process_record=str((folder/'process.json.gz').relative_to(ROOT))))
    original = {r['original_id']: r for r in rows if r['length_control'] == 'original'}
    long = [r for r in rows if r['length_control'] == 'padded']
    successful = [r for r in long if r['status'] == 'applied']
    times = [r['timings']['solve_apply_seconds'] for r in successful]
    statuses = dict(Counter(r['status'] for r in long))
    material_passes = sum(r['status'] == 'applied' for r in long if r['original_id'] in original)
    orientation_rejections = [r for r in long if r['original_id'] not in original and r['status'] == 'precheck-rejected']
    width_rejections = sum('beam width' in ' '.join(r['errors']) for r in orientation_rejections)
    direction_rejections = sum('directed-strand mismatch' in ' '.join(r['errors']) for r in orientation_rejections)
    before = json.loads((ROOT/'.development-artifacts/join-honeycomb-panel/code-state.json').read_text())
    after = json.loads((SOURCE/'code-state.json').read_text())
    assert all(v == after['files'].get(k) for k, v in before['files'].items() if k.startswith('backend/'))
    report = dict(date='2026-12-05', scope='20 longer-beam retries plus 14 unchanged short-beam controls',
                  original_dimensions_bp=[96,64], longer_dimensions_bp=[222,127],
                  crossbar_padding_per_end_bp=63, stem_additional_bp=63, attachment_shift_bp=63,
                  native_solver_unchanged_since_original_panel=True,
                  code_state_sha256=after['sha256'], statuses=statuses,
                  methodology=json.loads((SOURCE/'metadata.json').read_text()),
                  limits=['One serial observation per case; fresh Python workers, compiled/OS caches may be warm.',
                          'All accepted outputs serialized/reopened in memory and independently replayed; no parts published.',
                          'Attachment offsets from center preserved, not distances from the new beam ends.',
                          'Atomic geometry is unmeasured for early rejections; no F6 rerun in this length control.'],
                  rows=rows)
    raw = DEST/'raw/join-honeycomb-length-2026-12-05.json'
    raw.write_text(json.dumps(report, indent=2)+'\n')
    fields = ['original_case','angle','depth','original_bp','long_bp','face','roll','status','seconds',
              'attempts','clashes','piercings','replay','reason']
    compact = []
    for r in long:
        g = r['geometry'] or {}
        compact.append(dict(original_case=r['original_id'],angle=r['angle'],depth=r['depth'],
                            original_bp=r['original_attachment_bp'],long_bp=r['bp'],face=r['face'],roll=r['roll'],
                            status=r['status'],seconds=r['timings'].get('solve_apply_seconds',r['timings']['decision_seconds']),
                            attempts=r['attempts'],clashes=g.get('join_clashes'),piercings=g.get('ring_piercings'),
                            replay=r['replay'],reason=' '.join(r['errors'])))
    with (DEST/'raw/join-honeycomb-length-2026-12-05.csv').open('w', newline='') as out:
        writer = csv.DictWriter(out,fieldnames=fields,lineterminator='\n')
        writer.writeheader()
        writer.writerows(compact)
    lines = ['# Honeycomb Join: beam-length control', '',
             'December 5, 2026. Follow-up to the [46-case screen](join_honeycomb_panel.md). The original crossbar was 96 bp and the stem 64 bp. All 20 early-rejected cases were retried with a 222 bp crossbar and 127 bp stem through native Extrude and Join commands. Fourteen original material rejections were also reproduced with a read-only intersection observer.', '',
             'The crossbar has 63 bp more material on each end relative to the join; attachment bp therefore increases by 63. This preserves each original offset from the beam center. The stem adds 63 bp. Honeycomb repeats its helical phase every 21 bp, so these increments preserve phase. The former terminal stations are now interior stations; this does not claim that a T join can attach at the new free ends.', '',
             '**Longer-beam results:** '+', '.join(f'{count} {status}' for status,count in statuses.items())+'.', '',
             f'**{material_passes}/14 former material rejections now solve, Apply and replay.** Of the other six cases, {width_rejections} still reject width alignment and {direction_rejections} still reject directed scaffold/staple matching. More axial material does not repair those cross-section/strand-role constraints.', '',
             f'Successful solve + Apply: **{min(times):.2f}–{max(times):.2f} s**, median **{statistics.median(times):.2f} s**. Every accepted result has zero detected Join clashes, other contacts and ring piercings, and independently replays. Timings exclude source construction and replay. F6 was not rerun in this length control.', '',
             '## Was length responsible?', '',
             'All 14 reproduced material errors arise on the **Crossbar**, where a local corner-plane intersection lies outside its occupied bp0–95 span. These were finite-input-length rejections, not evidence of a general failure at those center-relative offsets. Six additional orientation cases were rejected before local intersections for width alignment or directed scaffold/staple compatibility; their longer-beam outcomes are listed below.', '',
             '| Original case | Beam angle | Depth | Attachment bp, original → longer | Longer result | Solve + Apply / rejection | Clashes / piercings |',
             '|---|---:|---:|---:|---|---:|---:|']
    for r in compact:
        metrics = 'unmeasured' if r['clashes'] is None else f"{r['clashes']} / {r['piercings']}"
        lines.append(f"| {r['original_case']} | {r['angle']}° | {r['depth']:g} | {r['original_bp']} → {r['long_bp']} | {r['status']} | {r['seconds']:.2f} s | {metrics} |")
    failures = [r for r in long if r['status'] == 'geometry-failed']
    if failures:
        lines += ['', '## Geometry failures exposed after adding material', '']
        for r in failures:
            preview = json.loads((SOURCE/r['id']/'preview.json').read_text())
            corner_ids = {hid for cut in preview['cuts'] for hid in (cut['host_helix_id'],cut['shaft_helix_id'])}
            conflicts = set(r['geometry']['conflict_helix_ids'])
            assert conflicts and conflicts.isdisjoint(corner_ids)
            assert all(i['status'] == 'inside' for i in r['intersections'])
            attempts = r['search']['attempts']
            assert all(set(a['geometry']['conflict_helix_ids']) == conflicts for a in attempts)
            minimum = min(a['geometry']['join_clashes'] for a in attempts)
            lines += [f"**{r['angle']}° / former bp{r['original_attachment_bp']} → bp{r['bp']} / depth{r['depth']:g}:** all local intersections now lie inside the beams, but the native search fails after {r['timings']['decision_seconds']:.2f} s and {r['attempts']} short-offset trials. Every trial retains at least {minimum} clashes involving the same non-corner helices; the best candidate has {r['geometry']['ring_piercings']} ring piercings and a maximum seam bond of {r['geometry']['max_seam_bond_nm']:.4f} nm. Apply remains blocked. This is a separate neighboring-helix clearance problem exposed by removing the length restriction, not a remaining insufficient-length rejection. No new atom-pair inspection or production fix was performed in this follow-up.", '']
    lines += ['', '## Original intersection evidence', '',
              'The observer calls the unchanged native intersection function and records its result or error. It never replaces a station, model or verdict. The first out-of-span intersection for each short-beam control was:', '',
              '| Case | Beam | Required station (bp) | Available span (bp) |', '|---|---|---:|---:|']
    for key,r in original.items():
        bad = next(x for x in r['intersections'] if x['status'] == 'rejected')
        assert bad['cluster'] == 'Crossbar'
        lines.append(f"| {key} | {bad['cluster']} | {bad['station_bp']:.3f} | {bad['span_bp'][0]}–{bad['span_bp'][1]} |")
    lines += ['', '## Reproduction and scope', '',
              'Run `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_join_honeycomb_length.py --output .development-artifacts/join-honeycomb-length-new`. The fixed 34-case plan includes 14 short controls followed by all 20 padded retries. Native source hashes are pinned; all backend sources match the original 46-case screen. Numerical threads are limited to one; workers run serially with a 240-second bound per case, including replay. The solver and acceptance thresholds were unchanged.', '',
              'Native construction histories, intersection observations and detailed per-attempt evidence remain under `.development-artifacts/join-honeycomb-length/`. All owned scratch directories were verified absent after completion. No `.nadoc` or `.nass` files are delivered by this benchmark.', '',
              '[Raw JSON](raw/join-honeycomb-length-2026-12-05.json) · [CSV](raw/join-honeycomb-length-2026-12-05.csv)', '']
    lines += ['', '## Native-model summary figure', '',
              '![Native geometry of the seven remaining rejections](figures/join_honeycomb_rejections.png)', '',
              '[PDF figure](figures/join_honeycomb_rejections.pdf) · [Measured rows, directed pairings, atom contacts and provenance](figures/join_honeycomb_rejections.json)', '',
              'The four rectangular settings Side1/roll150°, Side1/roll210°, Side1/roll270° and Side2/roll30° have side:left-end:right-end selected-row counts 2:1:2, 2:2:1, 2:4:4 and 2:1:2. Side1/roll0° has 2:2:2, but both end rows are displaced 1.9486 nm from the side row along the common width. These are limits of the current centered coplanar row pairing; added axial length cannot remove them. Alternative lateral registration or different pairings would require separate validation.', '',
              'The six-helix hexagonal Side2/roll30° control aligns its selected row widths exactly. Its left arm swaps scaffold/staple roles: for example, side Helix0 scaffold 3′ would meet end Helix6 staple 5′, and the reciprocal rail also swaps roles. The right arm preserves both roles. Thus the failure is strand-role continuity, not merely an incorrect 3′/5′ end combination.', '',
              'The native offset-zero candidate for the 120°/bp143/depth0.5 failure reproduces the benchmark geometry. Its two contacts are Stem Helix26 bp110 FORWARD OP1 ↔ Crossbar Helix1 bp143 REVERSE O5′ (0.0702 nm), and Stem Helix26 bp110 FORWARD O5′ ↔ Crossbar Helix1 bp143 REVERSE OP1 (0.0762 nm). Both are below the 0.08 nm clash cutoff, outside the canonical corner pairs. The figure uses actual native backbone/atom coordinates. Pose illustrations use recorded Move commands, and all 14 source/pose/candidate histories independently replay. No failed Join was applied or part published.', '']
    (DEST/'join_honeycomb_length.md').write_text('\n'.join(lines))
    print(json.dumps(dict(statuses=statuses,successful_min_s=min(times),successful_max_s=max(times)),indent=2))


if __name__ == '__main__':
    summarize()
