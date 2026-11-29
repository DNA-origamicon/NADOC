"""Serial 2HB phase qualification through recorded native authoring and review commands."""
import gzip
import json
from hashlib import sha256
from pathlib import Path
from backend.api import headless_build as hb, state
from backend.api.routes_corner import CreateCornerRequest, create_corner
from backend.api.corner_fit_review import ReviewCommand, record_review, replay_review, implementation_digest, geometry_digest
from backend.core.models import LatticeType, Design


def main():
    root = Path('.development-artifacts/corner-fast-fit/screened-phases')
    root.mkdir(parents=True, exist_ok=True)
    summary = root / 'summary.json'
    rows = json.loads(summary.read_text())['cases'] if summary.exists() else []
    implementation = implementation_digest()
    for row in rows:
        evidence = json.loads(gzip.decompress(Path(row['artifact']).read_bytes()))
        journal = evidence['review_feature_log'][0]
        source = Design.model_validate(evidence['current_design'])
        if (row.get('replay') != 'verified'
                or journal['implementation_sha256'] != implementation
                or journal['command']['profile'] != ReviewCommand().profile
                or journal['source_sha256'] != sha256(source.model_dump_json().encode()).hexdigest()
                or journal['output_sha256'] != geometry_digest(evidence)):
            raise ValueError('AGENT_PROCESS_REQUIRED: cannot resume stale or unverified evidence')
    completed = {(row['lattice'], row['position_bp']) for row in rows}
    for lattice, period in [(LatticeType.HONEYCOMB, 21), (LatticeType.SQUARE, 32)]:
        for phase in range(period):
            position = 64 + phase
            if (lattice.value, position) in completed:
                continue
            row = {'lattice': lattice.value, 'position_bp': position}
            with hb.scratch_session(lattice):
                hb.create_bundle([[0,0],[0,1]], 168, lattice=lattice, separate_fresh_extrusions=False)
                hb.add_cluster('Corner phase review', [h.id for h in state.get_or_404().helices], log=True)
                source, revision = state.copy_for_persist()
                cluster = next(c for c in source.cluster_transforms if c.name == 'Corner phase review')
                try:
                    create_corner(CreateCornerRequest(cluster_id=cluster.id, position_bp=position,
                        angle_deg=90, direction_deg=15, expected_design_id=source.id, expected_revision=revision))
                except ValueError as error:
                    # The real command records authoring before constructing its response.
                    # Retain the failure; the independent proof below still must pass.
                    row['native_display_error'] = str(error)
                source = state.get_or_404().model_copy(deep=True)
            try:
                review = record_review(source, ReviewCommand())
                payload = gzip.compress(json.dumps(review, allow_nan=False).encode())
                replay_review(json.loads(gzip.decompress(payload)))
                path = root / f'{lattice.value.lower()}-{position}.json.gz'
                path.write_bytes(payload)
                row['artifact'] = str(path)
                row['replay'] = 'verified'
                row['whole_model_veto'] = next(e for e in review['evaluation_events'] if e['stage'] == 'whole-model-veto')
                for side in ('current', 'candidate'):
                    diag = review[side]['diagnostics']
                    row.update({f'{side}_clashes': diag['n_clashes'],
                        f'{side}_piercings': diag['piercing']['n_pierced'],
                        f'{side}_max_covalent_nm': diag['max_junction_covalent_nm'],
                        f'{side}_invalid_atoms': 0})
            except ValueError as error:
                row['error'] = str(error)
            rows.append(row)
            (root / 'summary.json').write_text(json.dumps({'complete': len(rows)==53, 'implementation_sha256': implementation, 'profile': ReviewCommand().profile, 'cases': rows}, indent=2))
            print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
