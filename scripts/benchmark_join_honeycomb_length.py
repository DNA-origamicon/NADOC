"""Retry the HC panel's early rejections with phase-preserving beam padding.

Uses native Extrude/Join/Apply and independent replay. An observer records local
corner intersections without altering either their values or validation results.
Run serially under scripts/validation_guard.sh; no authored parts are published.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import benchmark_join_honeycomb as base  # noqa: E402


def panel():
    original = base.panel()
    material = [c for c in original if
                (c['domain'] == 'angle-position' and c['bp'] in (16, 80)) or
                c['domain'] == 'terminal-control']
    orientation = [c for c in original if
                   c['id'].startswith('orientation-roll') or
                   c['id'] in ('orientation-face30-roll30', 'hex-face30-roll30')]
    cases = [dict(c, id='original-'+c['id'], original_id=c['id'],
                  length_control='original', scaffold=False) for c in material]
    for c in material + orientation:
        cases.append(dict(c, id='long-'+c['id'], original_id=c['id'],
                          original_attachment_bp=c['bp'], bp=c['bp']+63,
                          source_dimensions=dict(host_length_bp=222, stem_length_bp=127),
                          length_control='padded', scaffold=False))
    assert len(cases) == 34 and len({c['id'] for c in cases}) == 34
    return cases


def code_state():
    hashes = base.code_state()['files']
    hashes[str(Path(__file__).resolve().relative_to(ROOT))] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return dict(sha256=hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(), files=hashes)


def worker(case, folder):
    from backend.core import join_angle_offsets
    from backend.api import state
    original = join_angle_offsets.intersection
    observations = []

    def observe(geo, hid, span, center, normal):
        lo, hi = span
        a, b = (geo[hid, bp, 'FORWARD'][1] for bp in (lo, hi))
        denominator = float((b-a) @ normal)
        station = lo+(hi-lo)*float((center-a) @ normal)/denominator if abs(denominator) >= 1e-10 else None
        design = state.get_or_404()
        cluster = next(c.name for c in design.cluster_transforms if hid in c.helix_ids)
        row = dict(cluster=cluster, helix_id=hid, span_bp=list(span), station_bp=station,
                   below_span_bp=max(0.,lo-station) if station is not None else None,
                   above_span_bp=max(0.,station-hi) if station is not None else None)
        observations.append(row)
        try:
            value = original(geo, hid, span, center, normal)
            row['status'] = 'inside'
            return value
        except ValueError as error:
            row.update(status='rejected', error=str(error))
            raise

    join_angle_offsets.intersection = observe
    try:
        base.worker(case, folder)
    finally:
        join_angle_offsets.intersection = original
        base.dump(folder/'intersections.json', observations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('.development-artifacts/join-honeycomb-length'))
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--timeout', type=float, default=240)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.list:
        print(json.dumps(panel(), indent=2))
    elif args.worker:
        worker(json.loads((args.worker/'case.json').read_text()), args.worker)
    else:
        base.run(args, cases=panel(), worker_script=Path(__file__).resolve(), fingerprint=code_state)


if __name__ == '__main__':
    main()
