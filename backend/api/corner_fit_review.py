"""Public read-only Corner placement review command and replayable review journal.

The review owns derived geometry, never a .nadoc part or an atomistic reference.
Its native source history remains intact. Every evaluation records the actual
command, input digest, implementation digest and output digest. Production
placement, save, export, simulation and part publication cannot consume it.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

from pydantic import BaseModel, ConfigDict
from typing import Literal


class ReviewCommand(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    tool: Literal['Review Corner Placement'] = 'Review Corner Placement'
    version: Literal[1] = 1
    profile: Literal['nonplanar-seed-v1', 'adaptive-closure-v1', 'screened-closure-v1', 'exact-lookup-v1', 'repair-piercing-v1'] = 'screened-closure-v1'


def implementation_digest():
    # Reviewed candidate code and the canonical provider are both dependencies.
    from backend.api.display_result_cache import provider_version
    root = Path(__file__).resolve().parents[2]
    lookup = root / 'experiments/corner_lookup.py'
    repair = root / 'experiments/corner_lookup_repair.py'
    return sha256((provider_version() + (lookup.read_text() if lookup.exists() else '')
                   + (repair.read_text() if repair.exists() else '')
                   + (root / 'experiments/corner_fast_fit.py').read_text()
                   + (root / 'scripts/corner_fit_review_worker.py').read_text()
                   + Path(__file__).read_text()).encode()).hexdigest()


def geometry_digest(evidence):
    value = {side: {key: evidence[side][key] for key in ('atoms', 'bonds')}
             for side in ('current', 'candidate')}
    if 'lookup_templates' in evidence:
        value['lookup_templates'] = evidence['lookup_templates']
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def record_review(source, command):
    """Execute the same command exposed by Help → geometry Review.

    A subprocess confines candidate numerical providers; the editor's modules,
    caches and active model never receive them. No shell, temporary part or
    filesystem fallback participates in the command.
    """
    command = ReviewCommand.model_validate(command)
    raw = source.model_dump_json()
    if len(raw.encode()) > 16 * 1024**2:
        raise ValueError('Corner review source exceeds its 16 MiB transport budget.')
    implementation = implementation_digest()
    request = json.dumps({'source': json.loads(raw), 'command': command.model_dump()})
    result = subprocess.run([sys.executable, '-m', 'scripts.corner_fit_review_worker'],
        input=request, capture_output=True, text=True,
        timeout=600 if command.profile == 'repair-piercing-v1' else 180,
        cwd=Path(__file__).resolve().parents[2],
        env={**os.environ, 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
             'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'})
    if result.returncode:
        raise ValueError(result.stderr[-4000:] or 'Corner review worker failed.')
    if len(result.stdout) > 256 * 1024**2:
        raise ValueError('Corner review exceeds its 256 MiB result budget.')
    evidence = json.loads(result.stdout)
    if 'error' in evidence:
        raise ValueError(evidence['error'])
    if implementation_digest() != implementation or source.model_dump_json() != raw:
        raise ValueError('Review inputs changed during evaluation; no result recorded.')
    evidence['review_feature_log'] = [{
        'label': 'F1: Review Corner Placement 1', 'command': command.model_dump(),
        'source_sha256': sha256(raw.encode()).hexdigest(),
        'implementation_sha256': implementation,
        'output_sha256': geometry_digest(evidence),
    }]
    if command.profile == 'exact-lookup-v1':
        from experiments.corner_lookup import Lookup
        inputs = Lookup().input_hashes
        recorded = [e['inputs'] for e in evidence['evaluation_events'] if e['stage'] == 'exact-lookup']
        if recorded != [inputs]:
            raise ValueError('Lookup inputs changed during evaluation; no result recorded.')
        evidence['review_feature_log'][0]['lookup_inputs'] = inputs
    evidence['candidate_process'] = [
        'Replay the complete native construction shown below; preserve all source features and inputs.',
        f'F1: Review Corner Placement 1 — {command.profile}; recorded source and provider digests bind this evaluation.',
        'Use terminal-frame non-planar seeds and analytic gradients for Corner phosphate bridges.',
        *(['Stop closure only on the explicit local screen; otherwise retain the 400-iteration fallback.']
          if command.profile != 'nonplanar-seed-v1' else []),
        *(['Veto the whole-model trial on nonfinite atoms, ring piercing, severe contact or backbone bond failure; reuse the exact approved reconstruction on veto.']
          if command.profile == 'screened-closure-v1' else []),
        'Retain both ordered seam sweeps and all surrounding atoms. Measure whole-model bonds, contacts and ring piercings independently.',
        'This is a review document; it cannot be applied, saved as a part, exported or simulated.',
    ]
    if command.profile == 'exact-lookup-v1':
        evidence['candidate_process'] = [
            'Replay the retained native Extrude, Make Cluster and Corner construction.',
            'F1: Review Corner Placement 1 — exact-lookup-v1; numeric table hashes are recorded in evaluation events.',
            'Construct native atom identities and bonds with bridge and closure minimizers disabled.',
            'Match both reciprocal seams by fixed endpoint atoms and insert topology; reject unmatched pairs.',
            'Apply proper rigid transforms of stored flexible coordinates and independently screen the assembled model.',
            'Read-only unapproved comparison; never save as a part, export or simulate this candidate.',
        ]
        evidence['review_notice'] = ('Current: approved native Corner solver. Candidate: exact endpoint/topology lookup '
            'with no bridge or closure solve. Whole-model defects remain visible; this is not production placement.')
    if command.profile == 'repair-piercing-v1':
        evidence['candidate_process'] = [
            'Replay the retained native Extrude, Make Cluster and Corner construction.',
            'F1: Review Corner Placement 1 — repair-piercing-v1.',
            'Detect pierced rings and identify implicated native Corner seam components.',
            'Use deterministic seed 8512026 and at most 24 rigid-body multistarts per implicated seam, with 800 closure iterations per trial.',
            'Keep duplex rings fixed; accept only fewer ring piercings with no severe contacts or backbone bond failures.',
            'Read-only unapproved comparison; never save as a part, export or simulate this candidate.',
        ]
        evidence['review_notice'] = ('Current: approved native Corner solver. Candidate: isolated multistart repair '
            'of detected ring piercings. Fixed duplex rings and authored topology are unchanged.')
    return evidence


def replay_review(evidence):
    """Independently execute a reopened journal; never trust stored coordinates."""
    from backend.core.models import Design
    rows = evidence.get('review_feature_log', [])
    if len(rows) != 1:
        raise ValueError('AGENT_PROCESS_REQUIRED: missing or unsupported review feature log')
    row = rows[0]
    if row.get('command', {}).get('profile') == 'exact-lookup-v1':
        from experiments.corner_lookup import Lookup
        if row.get('lookup_inputs') != Lookup().input_hashes:
            raise ValueError('AGENT_PROCESS_REQUIRED: lookup inputs changed')
    source = Design.model_validate(evidence['current_design'])
    if sha256(source.model_dump_json().encode()).hexdigest() != row['source_sha256']:
        raise ValueError('AGENT_PROCESS_REQUIRED: review source changed')
    if implementation_digest() != row['implementation_sha256']:
        raise ValueError('AGENT_PROCESS_REQUIRED: review implementation changed')
    if geometry_digest(evidence) != row['output_sha256']:
        raise ValueError('AGENT_PROCESS_REQUIRED: saved review coordinates changed')
    replayed = record_review(source, row['command'])
    if geometry_digest(replayed) != row['output_sha256']:
        raise ValueError('AGENT_PROCESS_REQUIRED: independent review replay differs')
    return {'status': 'verified', 'source_proof': replayed['source_proof'],
            'output_sha256': row['output_sha256']}
