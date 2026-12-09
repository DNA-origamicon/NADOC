"""Read-only checkpoint benchmark. Writes metrics only, never an authored design.

Run under the validation guard (or an explicitly authorized bounded exception).
"""
import argparse
import hashlib
import json
import resource
from pathlib import Path
from statistics import median
from time import perf_counter

from backend.api import state, headless_build as hb
from backend.api.crud import BundleRequest, create_bundle
from backend.core.models import Design
from backend.core.part_recovery_checkpoints import compact, payload_size


def measure(name, design):
    encoded, decoded = [], []
    for _ in range(3):
        start = perf_counter()
        payload, raw = state.encode_design_snapshot(design)
        encoded.append(perf_counter() - start)
        start = perf_counter()
        restored = state.decode_design_snapshot(payload)
        decoded.append(perf_counter() - start)
        assert restored.helices == design.helices and restored.strands == design.strands
    return dict(name=name, helices=len(design.helices), strands=len(design.strands),
                raw_bytes=raw, encoded_bytes=len(payload),
                encode_ms=median(encoded)*1000, decode_ms=median(decoded)*1000)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--snapshots-only', action='store_true')
    args = parser.parse_args()
    raw_source = args.source.read_bytes()
    report = {'snapshots': [], 'source_sha256': hashlib.sha256(raw_source).hexdigest()}
    for width, length in ((2, 32), (2, 128), (2, 512), (8, 128), (32, 128)):
        with hb.scratch_session():
            create_bundle(BundleRequest(cells=[[x, y] for x in range(width) for y in range(8)],
                                        length_bp=length, lattice_type='SQUARE'))
            report['snapshots'].append(measure(f'{width}x8-{length}bp', state.get_or_404()))
    source = Design.model_validate_json(raw_source)
    report['snapshots'].append(measure('Nvidia source', source))
    if args.snapshots_only:
        import psutil
        process = psutil.Process()
        before = process.memory_info().rss
        start = perf_counter()
        copies = [Design.model_validate_json(raw_source) for _ in range(4)]
        report['four_open_copies'] = {'load_seconds': perf_counter() - start,
            'additional_rss_bytes': process.memory_info().rss - before,
            'encoded_checkpoint_bytes': sum(len(state.encode_design_snapshot(d)[0]) for d in copies),
            'scope': 'Python document state only; excludes viewport geometry and rendering'}
        report['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        args.report.write_text(json.dumps(report, indent=2))
        print(json.dumps(report), flush=True)
        return
    from backend.api.part_recipe_edit import regenerate
    from backend.api.part_proof_commands import execute
    from backend.core.skip_occupancy import empty_skip_sites
    calls, elapsed = [], []
    def run(kind, design, params):
        start = perf_counter()
        updated = execute(kind, design, params)
        calls.append(kind)
        elapsed.append(perf_counter() - start)
        print(json.dumps({'command': len(calls), 'kind': kind, 'seconds': elapsed[-1]}), flush=True)
        return updated
    start = perf_counter()
    candidate = regenerate(source, source.feature_log, lambda: None, executor=run,
                           use_cache=False, preserve_document=False)
    report['regeneration_seconds'] = perf_counter() - start
    report['commands'] = len(calls)
    report['execution_seconds'] = sum(elapsed)
    report['rows'] = len(candidate.feature_log)
    report['orphan_skips'] = len(empty_skip_sites(candidate))
    report['retained_encoded_bytes'] = sum(map(payload_size, candidate.feature_log))
    report['retained_checkpoints'] = sum(bool(getattr(r, 'post_state_gz_b64', '')) for r in candidate.feature_log)
    report['storage_sweep'] = []
    for limit in (0, 1_000_000, 2_000_000, 4_000_000, 8_000_000, 16_000_000):
        rows = compact(candidate.feature_log, limit=limit)
        report['storage_sweep'].append(dict(limit_bytes=limit,
            retained_bytes=sum(map(payload_size, rows)),
            checkpoints=sum(bool(getattr(r, 'post_state_gz_b64', '')) for r in rows)))
    # Exact reopened tip navigation is a cache read, not another solver campaign.
    from backend.api.part_history_navigation import seek_recipe
    reopened = Design.model_validate_json(candidate.model_dump_json())
    start = perf_counter()
    restored = seek_recipe(reopened, -1)
    report['reopened_tip_seconds'] = perf_counter() - start
    assert restored.helices == candidate.helices and restored.strands == candidate.strands
    assert not report['orphan_skips']
    report['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    args.report.write_text(json.dumps(report, indent=2))
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
