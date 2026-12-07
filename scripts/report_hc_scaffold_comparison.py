"""Summarize completed, independently regenerated HC diagnostic comparisons."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import statistics


def generate(folder, destination):
    rows = json.loads((folder / 'results.json').read_text())
    assert len(rows) == 38 and all(r['status'] == 'verified' and r['code_unchanged'] for r in rows)
    assert all(all(v['verified'] for v in r['regeneration'].values()) for r in rows)
    assert all(json.loads(p.read_text())['scratch_removed'] for p in folder.glob('*/cleanup.json'))
    flat = []
    for row in rows:
        old = row['variants']['current']['geometry']
        candidate = row['variants']['reuse']['geometry']
        stable = row['variants'].get('stable', {}).get('geometry', {})
        flat.append(dict(case=row['case']['id'], current_clashes=old['clashes'], current_piercings=old['ring_piercings'],
            stable_clashes=stable.get('clashes'), stable_piercings=stable.get('ring_piercings'),
            candidate_clashes=candidate['clashes'], candidate_piercings=candidate['ring_piercings'],
            candidate_max_corner_bond_nm=max(j['max_bond_nm'] for j in candidate['junctions']),
            new_bonds_over_0_200nm=candidate['new_bonds_over_0_200nm'],
            current_total_bonds_over_0_200nm=old['bonds_over_0_200nm'],
            candidate_total_bonds_over_0_200nm=candidate['bonds_over_0_200nm'],
            max_displacement_nm=candidate['max_displacement_nm'],
            rigid_anchor_delta_nm=max(a['rigid_anchor_delta_nm'] for a in row['reuse_checks']['anchors']),
            outside_selection_delta_nm=row['variants']['reuse']['outside_selection_max_delta_nm'],
            all_corners_eligible=all(a['eligible'] for a in row['reuse_checks']['anchors']),
            donor_build_seconds=row['variants']['donor']['seconds'],
            current_build_seconds=row['variants']['current']['seconds'],
            candidate_transfer_seconds=row['variants']['reuse']['seconds']))
    clean = [r for r in flat if not (r['candidate_clashes'] or r['candidate_piercings'] or
                                   r['new_bonds_over_0_200nm'] or r['candidate_max_corner_bond_nm'] > .2)]
    formerly_bad = [r for r in flat if r['current_clashes'] or r['current_piercings']]
    repaired = [r for r in formerly_bad if r in clean]
    stable = [r for r in flat if r['stable_piercings'] is not None]
    stable_clean = [r for r in rows if 'stable' in r['variants'] and not (
        r['variants']['stable']['geometry']['ring_piercings'] or
        r['variants']['stable']['geometry']['clashes'] or
        r['variants']['stable']['geometry']['new_bonds_over_0_200nm']) and
        max(j['max_bond_nm'] for j in r['variants']['stable']['geometry']['junctions']) <= .2]
    raw = destination / 'raw/join-honeycomb-routing-ab-2026-12-05.json'
    phases = [sorted({j['endpoint_bp'][i] % 21 for row in rows
                      for j in row['variants']['reuse']['geometry']['junctions']}) for i in range(2)]
    compact = dict(label='A/B diagnostic — not an authored design or approved production geometry.',
        comparison=json.loads((folder / 'comparison.json').read_text()),
        data_dependencies=json.loads((folder / 'data-dependencies.json').read_text()),
        endpoint_bp_modulo_21_coverage=phases,
        evidence_hashes={r['case']['id']: {name: hashlib.sha256((folder / r['case']['id'] / name).read_bytes()).hexdigest()
            for name in ('coordinates.npz', 'identities.json.gz')} for r in rows},
        results=rows)
    raw.write_text(json.dumps(compact, indent=2)+'\n')
    with raw.with_suffix('.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, list(flat[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(flat)
    # Portable exact atom polygons behind the representative figure.
    import numpy as np
    evidence = []
    for name in ('grid-a120-bp48-d0.5', 'intermediate-a75-d1'):
        row = next(r for r in rows if r['case']['id'] == name)
        contacts = row['variants']['current']['geometry']['piercing_details']
        labels = json.loads(gzip.decompress((folder / name / 'identities.json.gz').read_bytes()))['atoms']
        with np.load(folder / name / 'coordinates.npz') as coordinates:
            ids = sorted({i for hit in contacts for i in [*hit['bond_serials'], *hit['ring_serials']]})
            evidence.append(dict(case=name, contacts=contacts, atoms={i:labels[i] for i in ids},
                coordinates={key:{i:coordinates[key][i].tolist() for i in ids} for key in ('current','stable','reuse')},
                native_process_sha256=row['case']['routing_sha256']))
    raw.with_name('join-honeycomb-routing-ab-contacts-2026-12-05.json').write_text(json.dumps(evidence, indent=2)+'\n')
    text = [
        '# HC Autoscaffold: isolated corner-preservation A/B comparison', '',
        '**A/B diagnostic — not an authored design or approved production geometry.**', '',
        'The user authorized “A/B testing authorized for this HC Autoscaffold plan”: the 38 applied '
        'HC Join inputs, focusing on eight post-Autoscaffold piercing failures, comparing stable fitting '
        'order and reuse of the original corner where its anchors and surroundings permit.', '',
        f'**Original-corner reuse: {len(clean)}/38 pass the scoped atom screen; '
        f'{len(repaired)}/{len(formerly_bad)} original piercing failures clear.** All 38 inputs and candidate '
        'states independently regenerate within 1e-9 nm. Production retains the current provider and '
        'its new rejection gate; this experiment does not make the eight blocked UI cases available.', '',
        f'**Stable order: {len(stable_clean)}/{len(stable)} sampled states are clear.** This comparison covers '
        'all eight failed inputs plus two clean controls. It sorts local atom identities, local bonds '
        'and environment coordinates, retaining the same native optimizer. Reuse is tested on all '
        '38; sorting is not claimed qualified on all 38. At long-beam 120°/bp79/depth2 '
        '(former short-beam bp16), sorting '
        'adds one clash and increases the piercing count from one to two.', '',
        '## Observed root cause', '',
        'Read-only tracing found seed bridges whose atom identities/order are unchanged and whose '
        'input coordinates differ only by floating-point roundoff. In the 120° example, a '
        '3.27e-15 nm input difference becomes a 0.222 nm seed-placement difference; at 75°, '
        '3.56e-15 nm becomes 0.189 nm. The later component closure can amplify those changed seeds '
        'further. This demonstrates sensitivity in the existing finite-difference seed fitter; '
        'it is not evidence of a real change in the rigid corner anchors. '
        '[Exact traced inputs and outputs](raw/join-honeycomb-routing-seeds-2026-12-05.json).', '',
        '## What changes', '',
        'Current is the normal native atom rebuild after recorded Seamed Autoscaffold. The donor '
        'is the clean native geometry immediately after Join. Both come from the original feature '
        'commands: Extrude, Rename Cluster, Extrude, Rename Cluster, Join, then Autoscaffold; '
        'pose-control cases also retain their actual Move/Rotate commands. Candidate copies only '
        'Corner-owned insert atoms and flexible endpoint phosphate atoms from the donor, requiring '
        'every rigid endpoint anchor to agree within 1e-9 nm. There is no fitted alignment, rounding '
        'of coordinates, change of bases, strand-role swap or connectivity change.', '',
        f'Maximum measured rigid-anchor discrepancy: '
        f'{max(r["rigid_anchor_delta_nm"] for r in flat):.3g} nm. '
        f'Largest Corner-associated bond after reuse: '
        f'{max(r["candidate_max_corner_bond_nm"] for r in flat):.4f} nm. '
        'All candidate atoms outside the defined Corner selection remain exactly equal to the current '
        'routed model. The complete candidate is screened against the routed environment, including '
        'new crossovers. The saved native documents/history, sequence, atom identities and bond graph '
        'are unchanged by each candidate provider.', '',
        '![Current, original-corner candidate, displacement and full-model context](figures/join_honeycomb_routing_ab.png)', '',
        'The first row follows the sugar ring moved across the helix 3/bp40 C6–N1 bond. '
        'The second follows the helix 2/bp27 insert O5′–C5′ bond through the helix 30/bp49 base ring. '
        'Current and Candidate use exactly the same local frame and scale. The source Join geometry '
        'already avoided these contacts; preserving it removes the newly introduced piercings.', '',
        '## Every tested input', '',
        '`long-` case names retain the original short-beam station. Their actual padded-beam '
        'attachment is 63 bp higher, preserving the center-relative position; the native case CSV '
        'records the actual station.', '',
        '| Case | Current piercings | Sorted piercings | Reuse piercings | Reuse clashes | Max corner bond (nm) |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for row in flat:
        stable_count = '—' if row['stable_piercings'] is None else row['stable_piercings']
        text.append(f"| {row['case']} | {row['current_piercings']} | {stable_count} | "
                    f"{row['candidate_piercings']} | {row['candidate_clashes']} | {row['candidate_max_corner_bond_nm']:.4f} |")
    text += ['', '## Bonds and limits', '',
        'Ordinary native crossover interpolation already produces bonds over 0.200 nm after F6, '
        'including C3′–O3′, P–O5′, O5′–C5′ and O3′–P. The report retains their whole-model counts '
        'rather than treating every bond as a Corner bond. Reuse is checked for additional long '
        'bonds, and the per-junction data checks all bonds touching movable Corner atoms. '
        'This is routing/placement evidence, not a statement that every ordinary interpolated '
        'chemical bond is at equilibrium or a simulation-readiness certificate.', '',
        'Seamless feasibility is unchanged: these same 38 inputs have no end-only route under the '
        'current retained-bond and extension constraints. Placement reuse cannot connect separate '
        'topological loops. Other phase/sequence/cross-section combinations and repeated editing '
        'workflows are not exhaustively qualified by this finite panel. In aggregate, the tested '
        f'3′ and 5′ endpoints cover {len(phases[0])} and {len(phases[1])} of the 21 bp phase stations '
        'respectively; this is not an exhaustive angle × phase-pair sweep.', '',
        f'Diagnostic transfer alone takes {min(r["candidate_transfer_seconds"] for r in flat):.3f}–'
        f'{max(r["candidate_transfer_seconds"] for r in flat):.3f} s '
        f'(median {statistics.median(r["candidate_transfer_seconds"] for r in flat):.3f} s). '
        'This excludes donor generation, current model generation, whole-model checking and independent '
        'regeneration; it is not an end-to-end speedup claim.', '',
        '## Reproduction and approval boundary', '',
        'The complete comparison record, immutable native process inputs, implementation archive, '
        'canonical-table archive and package versions are retained in '
        '`.development-artifacts/join-honeycomb-routing-ab/`. Extract the implementation and data '
        'archives only into an isolated checkout. Run '
        '`bash scripts/validation_guard.sh .venv/bin/python scripts/study_hc_scaffold_geometry.py '
        '--replay-inputs .development-artifacts/join-honeycomb-routing-ab '
        '--output .development-artifacts/join-honeycomb-routing-ab-new` to use only the frozen inputs. '
        'All workers are serial with one numerical thread and a 300-second '
        'bound. Original sources/histories are replayed before both generations. Owned scratch '
        'directories are removed after every case. A further fresh-process replay using only the '
        'frozen 120° input reproduces donor, current, sorted and reuse coordinates bit for bit; '
        'its receipt is in `.development-artifacts/join-honeycomb-routing-ab-frozen-replay/`. '
        'The three earlier native samples, outside this 38-case A/B grant, also pass Seamed '
        'without replacement geometry; see the [41-case native audit](join_honeycomb_routing.md).', '',
        'No normal display/export/simulation provider was changed, no geometry lock was regenerated '
        'and no candidate design was published. Production integration requires explicit review '
        'of this demonstrated behavior and a versioned replay path that preserves the same acceptance '
        'checks. The A/B grant alone does not authorize promotion.', '',
        '[Detailed measurements and per-junction deltas](raw/join-honeycomb-routing-ab-2026-12-05.json) · '
        '[Case CSV](raw/join-honeycomb-routing-ab-2026-12-05.csv) · '
        '[Exact illustrated contacts](raw/join-honeycomb-routing-ab-contacts-2026-12-05.json) · '
        '[Figure PDF](figures/join_honeycomb_routing_ab.pdf)', '',
    ]
    (destination / 'join_honeycomb_routing_ab.md').write_text('\n'.join(text))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=Path('.development-artifacts/join-honeycomb-routing-ab'))
    parser.add_argument('--destination', type=Path, default=Path('docs/performance'))
    args = parser.parse_args()
    generate(args.input, args.destination)
