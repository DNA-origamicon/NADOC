"""Load locally prepared, independently replayed Corner evidence for the review UI."""
import gzip
import json
from hashlib import sha256
from pathlib import Path

from backend.api.corner_fit_review import geometry_digest, implementation_digest
from backend.core.models import Design

ROOT = Path(__file__).resolve().parents[2] / '.development-artifacts/corner-fast-fit'


def prepared_review(review_id):
    lookup_reviews = {'lookup-2hb': 'lookup-2hb.json.gz',
                      'lookup-85-repair': 'donors/85-depth-repair.json.gz',
                      'lookup-85-contact': 'lookup-85-contact.json.gz',
                      'lookup-85': 'lookup-85.json.gz'}
    if review_id not in {'hc2', 'six-hb', 'hc2-rejected', *lookup_reviews}:
        raise ValueError('Unknown prepared Corner review.')
    path = (ROOT.parent / 'corner-lookup' / lookup_reviews[review_id]
            if review_id in lookup_reviews else ROOT / f'{review_id}.json.gz')
    if not path.is_file():
        raise ValueError('This local review has not been prepared. Use Review Corner Placement on an open part.')
    with gzip.open(path, 'rb') as stream:
        raw = stream.read(256 * 1024**2 + 1)
    if len(raw) > 256 * 1024**2:
        raise ValueError('Prepared review exceeds its size budget.')
    evidence = json.loads(raw)
    rows = evidence.get('review_feature_log', [])
    if len(rows) != 1:
        raise ValueError('AGENT_PROCESS_REQUIRED: missing review journal')
    row = rows[0]
    source = Design.model_validate(evidence['current_design'])
    if (row['implementation_sha256'] != implementation_digest()
            or row['source_sha256'] != sha256(source.model_dump_json().encode()).hexdigest()
            or row['output_sha256'] != geometry_digest(evidence)
            or evidence['candidate_design'] != evidence['current_design']):
        raise ValueError('AGENT_PROCESS_REQUIRED: this review is stale or changed; regenerate and independently replay it.')
    if row['command']['profile'] == 'exact-lookup-v1':
        from experiments.corner_lookup import Lookup
        if row.get('lookup_inputs') != Lookup().input_hashes:
            raise ValueError('AGENT_PROCESS_REQUIRED: lookup table changed; regenerate review.')
        phase_path=ROOT.parent/'corner-lookup/phase-sweep.json'
        if phase_path.is_file():
            phases=json.loads(phase_path.read_text())
            if (len(phases.get('cases',[]))==32
                    and phases.get('implementation_sha256')==implementation_digest()
                    and phases.get('library_inputs')==row['lookup_inputs']):
                evidence['lookup_phase_sweep']=phases
    summary = ROOT / 'screened-phases/summary.json'
    if summary.is_file():
        phases = json.loads(summary.read_text())
        if (phases.get('complete') and len(phases.get('cases', [])) == 53
                and phases.get('implementation_sha256') == implementation_digest()
                and phases.get('profile') == row['command']['profile']):
            evidence['phase_sweep'] = phases
    return evidence
