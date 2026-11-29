"""Execute and independently replay the public read-only Corner review command.

Outputs are review journals, never parts, physical references or simulation seeds.
"""
import argparse
import gzip
import json
import tempfile
from pathlib import Path

from backend.api.corner_fit_review import ReviewCommand, record_review, replay_review
from backend.core.models import Design


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--control', help='Read a native source from an existing review bundle')
    parser.add_argument('--profile', choices=['adaptive-closure-v1', 'nonplanar-seed-v1', 'screened-closure-v1', 'exact-lookup-v1', 'repair-piercing-v1'], default='screened-closure-v1')
    args = parser.parse_args()
    raw = args.source.read_bytes()
    value = json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)
    if args.control:
        value = value if args.control == 'main' else value['controls'][args.control]
        value = value['current_design']
    source = Design.model_validate(value)
    review = record_review(source, ReviewCommand(profile=args.profile))
    payload = gzip.compress(json.dumps(review, allow_nan=False).encode())
    if args.output.suffixes[-2:] != ['.json', '.gz']:
        raise ValueError('Review output must be .json.gz; never .nadoc')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Independently replay an actual saved/reopened journal before atomic publication.
    with tempfile.NamedTemporaryFile(dir=args.output.parent, prefix='.corner-review-', delete=False) as stream:
        pending = Path(stream.name)
        stream.write(payload)
    try:
        receipt = replay_review(json.loads(gzip.decompress(pending.read_bytes())))
        pending.replace(args.output)
    finally:
        pending.unlink(missing_ok=True)
    print(json.dumps({'output': str(args.output), 'replay': receipt['status'],
        'timing': review['timing'], 'metrics': {side: {
            'clashes': review[side]['diagnostics']['n_clashes'],
            'piercings': review[side]['diagnostics']['piercing']['n_pierced'],
            'max_bond_nm': review[side]['diagnostics']['max_junction_covalent_nm']}
            for side in ('current', 'candidate')},
        'closure_iterations': [e for e in review['evaluation_events'] if e['stage'] == 'closure']}, indent=2))


if __name__ == '__main__':
    main()
