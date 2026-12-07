"""Report the approved native HC Autoscaffold integration separately from its A/B evidence."""
import csv
import json
from pathlib import Path
import statistics

from scripts.report_join_honeycomb_routing import compact


def generate():
    root = Path('.development-artifacts')
    runs = [root / 'join-honeycomb-routing-preserved', root / 'join-honeycomb-routing-initial-preserved']
    rows = [r for folder in runs for r in json.loads((folder / 'results.json').read_text())]
    assert len(rows) == 41 and len({r['case']['id'] for r in rows}) == 41
    assert all(r['code_unchanged'] for r in rows)
    seamed = [r['modes']['seamed'] for r in rows]
    seamless = [r['modes']['seamless'] for r in rows]
    assert all(r['status'] == 'passed' and r['audit']['status'] == 'verified' for r in seamed)
    assert all(r['status'] == 'rejected' and r['original_retained'] and 'infeasible' in r['error'] for r in seamless)
    assert all(not r['geometry'][k] for r in seamed for k in ('join_clashes', 'other_contacts', 'ring_piercings'))
    for folder in runs:
        for receipt in folder.glob('*/cleanup.json'):
            assert json.loads(receipt.read_text())['scratch_removed']
            assert not Path(json.loads(receipt.with_name('inventory.json').read_text())['scratch']).exists()
    dest = Path('docs/performance')
    raw = dest / 'raw/join-honeycomb-routing-preserved-2026-12-06.json'
    raw.write_text(json.dumps(dict(
        approval='Approve guarded corner preservation',
        approval_reply='call_1ada32bb4cdb4fc688af3a60007e15d3 item 0',
        scope='41 distinct native applied HC Join inputs; both public Autoscaffold modes',
        runs=[dict(path=str(folder), metadata=json.loads((folder/'metadata.json').read_text())) for folder in runs],
        results=[compact(row) for row in rows]), indent=2)+'\n')
    flat = []
    for row in rows:
        case = row['case']
        for mode, result in row['modes'].items():
            geom = result.get('geometry', {})
            flat.append(dict(case=case['id'], angle_deg=case['angle'], attachment_bp=case['bp'], depth=case['depth'],
                roll_deg=case['roll'], world_rotation_deg=case['world_rotation'], mode=mode, status=result['status'],
                seconds=result['routing_seconds'], clashes=geom.get('join_clashes'), other_contacts=geom.get('other_contacts'),
                piercings=geom.get('ring_piercings'), max_join_bond_nm=geom.get('max_seam_bond_nm'),
                replay=result.get('audit', {}).get('status'), reason=result.get('error', '')))
    with raw.with_suffix('.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(flat)
    times = [r['routing_seconds'] for r in seamed]
    report = [
        '# Guarded HC Autoscaffold corner preservation', '',
        'Production validation: December 6, 2026.', '',
        '**41/41 Seamed cases pass; all eight previous piercing failures recover.** All accepted models have one scaffold covering every original occupied site and helix, preserve the directed Join bonds, staples and cluster poses, and independently replay after serialization. Whole-model screens report zero atom clashes and zero ring piercings.', '',
        '**Seamless remains infeasible for all 41 inputs under the existing retained-bond, end-only crossover and one-period extension rules.** Each rejection leaves the original design unchanged and provides a specific reason. This is a result for this candidate graph and tested inputs, not a claim that all honeycomb designs lack Seamless routes.', '',
        'The user approved the [demonstrated A/B method](join_honeycomb_routing_ab.md) on December 5, 2026. New public UI and headless HC Autoscaffold commands record `join_corner_preservation: 1` and `join_geometry_validation: 1`. Only original Corner-owned movable atoms are copied, with identical link records, atom identities and rigid endpoint anchors within 1e-9 nm. The complete resulting model must pass the existing clash/piercing checks and every bond touching a restored atom must be at most 0.200 nm. Unsafe reuse falls back to native fitting, which still must pass the final command gate before commit.', '',
        'Sources are regenerated from the actual preceding feature commands and original recipe root, never from saved atom coordinates or recovery snapshots. New and legacy placement have separate in-memory and persistent cache identities. The background worker validates this same native result; it never sends preserved HC models through the general Corner library replacement/repair path. Pending Full display already uses the preserved landmarks. Old commands without the new version retain the legacy behavior. Full-view landmarks and partial atom builds use the guarded coordinates; physical coordinate overrides retain their own authority.', '',
        f'Public Seamed command time, including routing and geometry acceptance: **{min(times):.3f}–{max(times):.3f} s; median {statistics.median(times):.3f} s**. These are single serial trials with one numerical thread; initial Join reconstruction, separate geometry audit and independent replay are excluded. This integration establishes validity, not a two-second performance result.', '',
        'The unchanged native ordinary crossover interpolation still contains bonds above 0.200 nm, as documented in the A/B report. The preservation method does not modify those atoms. Passing these geometry screens is not an equilibrated molecular model.', '',
        '## All applied Join configurations', '',
        'Long-case IDs preserve their original short-beam station; the actual attachment bp below includes the +63 bp padding. The three `initial-` rows are earlier native samples absent from the later 38-case panel.', '',
        '| Case | Angle | Actual bp | Depth | Seamed seconds | Clash / piercing | Replay | Seamless |',
        '|---|---:|---:|---:|---:|---|---|---|',
    ]
    for row in rows:
        c, r = row['case'], row['modes']['seamed']
        report.append(f"| {c['id']} | {c['angle']}° | {c['bp']} | {c['depth']:g} | {r['routing_seconds']:.3f} | 0 / 0 | Verified | Infeasible |")
    report += ['', '## Validation and limits', '',
        'Each case uses its unchanged original native construction process, verifies the input authoring fingerprint, runs both public commands independently, checks routing coverage/occupancy/junctions/end clearance and whole-model geometry, serializes/reopens the accepted result and independently executes its history with the donor cache cleared. All 41 owned scratch directories were removed and their absence verified. No authored design was published.', '',
        'The matrix timings precede the final persistent-cache/background-display wiring; the 120° regression verifies exact cached and uncached coordinates after that wiring. The 38-case matrix preceded additional guards for inactive history cursors, physical-reference donors, missing rigid anchors and atomic refusal of routing from a historical cursor; those guards do not change the ordinary native inputs in the matrix. They were checked with focused regressions, the cold-reopen A/B oracle, and the subsequent three earlier samples. Both source revisions are bound in the run metadata.', '',
        'App validation exposed a false “provider changed” rejection: the server imported files through `frontend/../backend`, while spawned workers used canonical paths. Dependency hashes now normalize paths; content checks remain strict. A separate concurrent SQLite WAL startup race now retries BUSY/LOCKED within its existing 100 ms bound. The validation receipt retains the failed app attempts and the focused baseline comparison; neither fix changes molecular coordinates.', '',
        'The focused native regression keeps the 120° legacy piercing as a failing control and requires exact equality with the approved A/B oracle, cold-reopen equality, matching Full/partial-view atoms, mismatched-anchor refusal, and atomic rejection of an injected bad donor. New HC routing requests from a historical cursor are refused atomically: the existing recorder leaves such edits unverified, so the user must return to Latest. The existing square Join, native Corner, cache and history tests cover shared consumers. Browser verification and the focused test results are recorded in the [validation receipt](raw/join-honeycomb-routing-preservation-validation-2026-12-06.json). Frontend main.js LOC delta for this task: 0.', '',
        'The other 28 beam configurations rejected by Join have no applied Join to route; their specific reasons remain in the [original routing audit](join_honeycomb_routing.md). This finite panel does not qualify every sequence, cross-section, phase-pair combination or later editing workflow. Numerical seed sensitivity remains in the legacy fitter; guarded preservation avoids rebuilding matching solved corners into a different solution.', '',
        '[Detailed results](raw/join-honeycomb-routing-preserved-2026-12-06.json) · [CSV with rejection reasons](raw/join-honeycomb-routing-preserved-2026-12-06.csv)', '',
    ]
    (dest / 'join_honeycomb_routing_preserved.md').write_text('\n'.join(report))
    print(json.dumps(dict(seamed_pass=len(seamed), seamless_infeasible=len(seamless),
                          median_seconds=statistics.median(times), max_seconds=max(times))))


if __name__ == '__main__':
    generate()
