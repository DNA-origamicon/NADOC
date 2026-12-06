"""Summarize the bounded native HC benchmark without changing any models."""
import csv
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'.development-artifacts/join-honeycomb-panel'
DEST = ROOT/'docs/performance'


def category(row):
    if row['status'] == 'applied':
        return 'applied'
    message = ' '.join(str(e) for e in row.get('errors', []))
    if 'beam width' in message:
        return 'width-mismatch'
    if 'directed-strand mismatch' in message:
        return 'strand-direction-mismatch'
    if 'material on both sides' in message:
        return 'intersection-outside-material'
    return row['status']


def summarize():
    from collections import Counter
    rows = json.loads((SOURCE/'results.json').read_text())
    assert len(rows) == 46
    simplified = []
    for row in rows:
        case = row['case']
        assert row['code_unchanged']
        assert json.loads((SOURCE/case['id']/'cleanup.json').read_text())['scratch_removed']
        attempts = (row.get('search') or {}).get('attempts', [])
        final = row.get('geometry')
        if row['status'] == 'applied':
            assert row['applied_audit']['status'] == 'verified'
            assert final['join_clashes'] == final['ring_piercings'] == final['other_contacts'] == 0
        simplified.append(dict(**case, status=row['status'], classification=category(row),
            timings=row['timings'], geometry=final, errors=row.get('errors', []),
            failure=row.get('failure'), attempts=len(attempts),
            search_stop=(row.get('search') or {}).get('stop_reason'),
            short_offset_trials=[a['short_connection_offset_bp'] for a in attempts],
            corner_choice_trials=[a.get('corner_candidate_indices', {}) for a in attempts],
            seam_count_trials=[a.get('seam_insert_counts', {}) for a in attempts],
            attempt_checks=[a.get('geometry') for a in attempts],
            replay=row.get('applied_audit', {}).get('status'),
            autoscaffold={k:v for k,v in row.get('autoscaffold', {}).items() if k!='audit'},
            autoscaffold_replay=row.get('autoscaffold', {}).get('audit', {}).get('status'),
            peak_rss_mib=row.get('peak_rss_mib'),
            local_process_record=f".development-artifacts/join-honeycomb-panel/{case['id']}/process.json.gz",
            process_sha256=hashlib.sha256((SOURCE/case['id']/'process.json.gz').read_bytes()).hexdigest()))
    applied = [r for r in simplified if r['status'] == 'applied']
    values = [r['timings']['solve_apply_seconds'] for r in applied]
    statuses = dict(Counter(r['status'] for r in simplified))
    reasons = dict(Counter(r['classification'] for r in simplified))
    meta = json.loads((SOURCE/'metadata.json').read_text())
    report = dict(date='2026-12-05', scope='46 native honeycomb End to side cases; no production solver changes',
        methodology=meta, statuses=statuses, classifications=reasons,
        timing=dict(success_min_s=min(values), success_median_s=statistics.median(values), success_max_s=max(values)),
        limits=['Single observation per case; exploratory screen, not replicated performance estimates.',
                'Fresh serial Python workers; BLAS/OpenMP threads=1; existing compiled-code and OS caches may be warm.',
                'Solve/Apply includes face catalog, selections and native arrangements; excludes input construction, replay and F6.',
                'All applied outputs reopened in memory from JSON and independently replayed; no authored part files published.',
                'F6 tested on five selected cases for one scaffold, full helix coverage, preserved corner bonds and replay; no post-F6 atomic geometry screen.',
                'Unscreened geometry is null, not zero. Geometry-failed metrics are from the best rejected candidate.',
                'Relative orientations only sampled at depth0.5; no exhaustive angle/position boundary search.'],
        rows=simplified)
    inspection = SOURCE/'failure-inspection/pairs.json'
    if inspection.exists():
        report['failure_inspection'] = json.loads(inspection.read_text())
    raw = DEST/'raw/join-honeycomb-panel-2026-12-05.json'
    raw.write_text(json.dumps(report,indent=2)+'\n')
    csv_path = DEST/'raw/join-honeycomb-panel-2026-12-05.csv'
    fields = ['id','shape','domain','angle','bp','depth','face','roll','world_rotation','initial_stem_rotation','status','classification','solve_apply_seconds','decision_seconds','attempts','clashes','piercings','max_seam_bond_nm','replay','autoscaffold','reason']
    with csv_path.open('w',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=fields,lineterminator='\n');writer.writeheader()
        for r in simplified:
            g=r['geometry'] or {}
            writer.writerow({**{k:r[k] for k in fields if k in r and k!='autoscaffold'},
                'solve_apply_seconds':r['timings'].get('solve_apply_seconds'),
                'decision_seconds':r['timings'].get('decision_seconds'),
                'clashes':g.get('join_clashes'),'piercings':g.get('ring_piercings'),
                'max_seam_bond_nm':g.get('max_seam_bond_nm'),'autoscaffold':r['autoscaffold'].get('status'),
                'reason':' '.join(str(e) for e in r['errors'])})
    lines=['# Honeycomb Join angle, orientation and position screen', '',
        'December 5, 2026. Native 4×4 HC crossbar (96 bp) and stem (64 bp), plus two six-helix hexagonal controls. Algorithm 6, maximum eight unpaired bases per seam. Both beams are created by native Extrude operations, renamed, and joined through the same headless command routes as the UI. Source, accepted Join and selected F6 histories were independently replayed. No molecular placement rules or acceptance thresholds changed.', '',
        '**46 cases: 25 applied/replayed; 20 pre-geometry rejections; one geometry failure.** Every applied result has zero detected join clashes, other contacts and ring piercings. All five selected Seamed F6 checks produced one scaffold covering all 32 helices, preserved corner bonds and replayed. No worker errors or timeouts occurred.', '',
        f"Successful solve + Apply: **{min(values):.2f}–{max(values):.2f} s**, median **{statistics.median(values):.2f} s**. This is a single-run screen in fresh serial workers, not a paired optimization study or UI-frame measurement. Source creation, replay and F6 are timed separately. The two-second target remains unmet.", '',
        '## Angle and attachment-position grid', '',
        'The beam angle is measured from the side beam’s forward axis to the outgoing stem; its two corner turns are complementary. Positions are bp along the side beam (occupied range 0–95), using bp48 as the center reference. Standard side face `hc-0`, end cap `end`, axial end roll180°. Depth0.5 has four corners and twelve short-connected stem helices; depth2 has sixteen corners.', '',
        '| Angle | Depth | bp16 | bp32 | bp48 | bp64 | bp80 |', '|---:|---:|---:|---:|---:|---:|---:|']
    for angle in (60,90,120):
        for depth in (.5,2):
            cells=[]
            for bp in (16,32,48,64,80):
                r=next(x for x in simplified if x['domain']=='angle-position' and (x['angle'],x['depth'],x['bp'])==(angle,depth,bp))
                if r['status']=='applied':cell=f"{r['timings']['solve_apply_seconds']:.2f} s"
                elif r['status']=='geometry-failed':cell=f"**Clash failure · {r['timings']['decision_seconds']:.2f} s**"
                else:cell=f"Material reject · {r['timings']['decision_seconds']:.2f} s"
                cells.append(cell)
            lines.append(f"| {angle}° | {depth:g} | "+' | '.join(cells)+' |')
    lines += ['', 'All twelve bp16/bp80 grid cases, plus bp0/bp95 controls, reject because a local corner plane falls outside the 96 bp crossbar. These are finite-input-length rejections, not evidence of angle or center-relative position incompatibility. See the [longer-beam retries](join_honeycomb_length.md) for the subsequent control with added material. All main-grid bp32/48/64 combinations pass except 120°/bp32/depth0.5.', '',
        '## Domains to address', '',
        '1. **Neighbor clearance around non-corner helices.** At 120°/bp32/depth0.5, all nine short-connection offsets (0, −1, +1, −2, +2, −3, +3, −4, +4) retain the same two clashes. The best rejected candidate has zero ring piercings and a maximum seam bond of 0.1834 nm; rejection takes 40.42 s. Conflicting native helices are Crossbar cells (0,1)/(0,3) and Stem cells (10,0)/(10,2), all outside the four canonical corner pairs. The short connections target different, deeper Crossbar cells (1,0)/(1,2). The local cap uses its selected target’s plane; it does not account for every shallower neighboring retained HC helix. This is the leading construction issue to investigate. Depth2 at this station passes.', '',
        '2. **Short-connection retry cost.** The slowest accepted case is 120°/bp64/depth0.5: 36.16 s, eight short-offset attempts, finally −4 bp. Canonical corner choices stay unchanged throughout. The 90°/bp32/depth0.5 case takes 27.14 s and six offsets. These trials repeatedly encounter linker ring piercings; the final accepted models have none. Better short-connection starting positions are a more direct next target than expanding the corner-library search.', '',
        '3. **Sensitivity to global coordinates.** The ordinary 90°/bp48/depth0.5 control takes five attempts and accepts +2 bp; rotating both beams together by 30° takes six attempts and accepts −3 bp. Canonical templates, offsets and counts are identical. Both results pass all Join gates and replay, but the non-corner fitting/search is not strictly invariant under a rigid scene rotation. Rotating only the initial stem by30° and translating it before selection still solves, confirming that Join handles the initial placement; its rejected trials also differ. Test a common local coordinate frame before relaxing any geometry criterion.', '',
        '4. **Relative orientation compatibility.** Five rectangular orientation controls reject width alignment; the 30° hexagonal control rejects directed scaffold/staple compatibility. Rejections take 0.019–0.040 s and do not run atom validation. The opposite rectangular side and the 60° hexagonal face control both solve. These are pairing constraints under the current opposed coplanar construction, not generic oblique-angle failures.', '',
        'Suggested next bounded tests: native neighbor-aware non-corner cap candidates around the failed 120°/bp32 case; rigid-frame covariance of identical endpoint problems; then short-connector offset seeds on the two slowest accepted cases. Any changed molecular placement needs its separate concrete A/B evidence and authorization. No such change or A/B geometry experiment is part of this benchmark.', '',
        '## Remaining controls', '', '| Case | Beam angle | bp | Depth | Side face / end roll | Result | Time |', '|---|---:|---:|---:|---|---|---:|']
    for r in simplified:
        if r['domain']=='angle-position':continue
        t=r['timings'].get('solve_apply_seconds',r['timings'].get('decision_seconds',0))
        lines.append(f"| {r['id']} | {r['angle']}° | {r['bp']} | {r['depth']:g} | hc-{r['face']} / {r['roll']}° | {r['classification']} | {t:.2f} s |")
    lines += ['', '## Reproduction and scope', '',
        'Run `bash scripts/validation_guard.sh .venv/bin/python scripts/benchmark_join_honeycomb.py --output .development-artifacts/join-honeycomb-panel-new`. `--list` lists the fixed46 cases; `--only CASE…` runs selected controls. The 180-second worker bound includes source construction, Join, replay and optional F6. Native Join search remains bounded to64 attempts. Workers run serially with numerical threads set to1 and an owned scratch directory removed after every case. Runtime source hashes are pinned; a source edit stops new admissions.', '',
        'Full native construction histories, source hashes, per-attempt checks and timings remain under `.development-artifacts/join-honeycomb-panel/`. This report delivers no new `.nadoc` part. Precheck and construction rejections have **unmeasured** atomic geometry, not zero errors. Rejected geometry metrics describe the best candidate; failed intermediate trials of successful cases are retained in the raw data. F6 validation covers routing/coverage/replay only, not a second atomic screen after F6. Counts do not prove full coverage of all depths, lattice sizes, offsets or orientations.', '',
        '[Raw JSON](raw/join-honeycomb-panel-2026-12-05.json) · [CSV](raw/join-honeycomb-panel-2026-12-05.csv)', '']
    if inspection.exists():
        frames=json.loads(inspection.read_text())
        pairs=frames[0]['pairs'] if frames else []
        lines += ['The additional read-only native preview inspection identified these retained atom pairs (same coordinates in all nine offset trials):', '', '| First atom | Second atom | Distance |', '|---|---|---:|']
        for p in pairs:
            labels=[f"{a['helix_id']} · bp{a['bp']} · {a['direction']} · {a['atom']}" for a in p['atoms']]
            lines.append(f"| {labels[0]} | {labels[1]} | {p['distance_nm']:.4f} nm |")
        lines += ['', 'Neither atom in these pairs belongs to a linker/crossover. The cutoff is 0.08 nm. This inspection observes the unchanged native preview and retains each inspected candidate’s native process; it does not publish a failed model or modify its atoms.', '']
    (DEST/'join_honeycomb_panel.md').write_text('\n'.join(lines))
    print(json.dumps(dict(statuses=statuses,classifications=reasons,timing=report['timing']),indent=2))
    return report


if __name__=='__main__':
    summarize()
