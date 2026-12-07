"""Repeatable read-only preview benchmark from recorded campaign inputs."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
from time import perf_counter


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases', nargs='+', default=['hc-a90-d0-bp84:small', 'hc-a90-d0-bp84:large',
                                                 'square-a90-d0-bp100:small', 'square-a90-d0-bp100:large'])
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--repeat', type=int, default=1)
    p.add_argument('--native', action='store_true')
    args = p.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE') != '1':
        return subprocess.call(['scripts/validation_guard.sh', sys.executable, '-m', 'scripts.benchmark_corner_library_preview', *sys.argv[1:]])
    from backend.api.corner_library_worker import evaluate
    from scripts.study_corner_phase_library import load_input
    from backend.library.corner_preview_library import library_root
    code = [Path(__file__), *Path('backend/api').glob('corner_library*.py'),
            Path('backend/library/corner_preview_library.py'), Path('experiments/corner_lookup.py'),
            Path('experiments/corner_lookup_fast.py'), Path('experiments/corner_campaign_repair.py'),
            Path('scripts/study_corner_angle_library.py')]
    provenance = dict(platform=platform.platform(), python=platform.python_version(),
        git_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
        code_sha256={str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in code},
        library_manifest_sha256=hashlib.sha256((library_root()/'manifest.json').read_bytes()).hexdigest()
            if (library_root()/'manifest.json').is_file() else None)
    results = []
    for case in args.cases:
        name, size = case.split(':')
        root = Path('.development-artifacts/corner-template-campaign-5deg/cases') / name
        path = root / (size + '-input.json.gz')
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        assert sha == json.loads((root/'inputs.json').read_text())['files'][path.name]
        design = load_input(path)  # independently replay the actual stored feature log
        original = design.model_dump_json()
        angle = json.loads((root/'inputs.json').read_text())['spec']['angle']
        for attempt in range(args.repeat):
            start = perf_counter(); events = []
            def emit(event):
                events.append(dict(type=event['type'], received_ms=1000*(perf_counter()-start),
                                   score=event['score'], timings=event.get('timings'),
                                   validated=event['candidate'].get('geometry_validated')))
            result = evaluate(design, angle, lambda: None, emit)
            assert original == design.model_dump_json()
            row = dict(case=case, repeat=attempt, input_sha256=sha, feature_replay='verified',
                       source_unchanged=True, events=events, result=result)
            if args.native:
                from scripts.benchmark_corner_warm_start import build
                _, _, row['native_build_ms'] = build(design)
            results.append(row)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(dict(**provenance, recipe='Replay hashed native history; disposable worker, exact library match, seam and whole-model audits, bounded local repair. No persisted geometry.', results=results), indent=2)+'\n')
            print(case, attempt, json.dumps(result), flush=True)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
