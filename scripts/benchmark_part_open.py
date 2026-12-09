"""Serial, real-browser cold openings of explicitly selected existing parts.

Run through validation_guard.sh. Each child uses the isolated launcher and its
failure-safe cleanup; only reports, logs and review PNGs persist under --output.
Review/remove the PNGs after the run. Never writes the selected original parts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def interrupt(_signal, _frame):
    # Let main's child cleanup run when a batch is externally stopped.
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', nargs='+', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--repeats', type=int, default=3)
    args = parser.parse_args()
    if os.environ.get('NADOC_VALIDATION_SCOPE') != '1':
        parser.error('Run through scripts/validation_guard.sh')
    if args.repeats < 1:
        parser.error('--repeats must be positive')
    sources = [source.resolve(strict=True) for source in args.sources]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    results = []
    for index, source in enumerate(sources):
        raw = source.read_bytes()
        design = json.loads(raw)
        inventory = dict(source=str(source), sha256=hashlib.sha256(raw).hexdigest(),
            bytes=len(raw), helices=len(design.get('helices', [])),
            strands=len(design.get('strands', [])), features=len(design.get('feature_log', [])),
            deformations=len(design.get('deformations', [])),
            bases=sum(abs(d['end_bp'] - d['start_bp']) + 1
                      for s in design.get('strands', []) for d in s.get('domains', [])))
        del design, raw
        for repeat in range(args.repeats):
            report = output / f'case-{index + 1}-run-{repeat + 1}'
            env = {**os.environ, 'NADOC_HISTORY_E2E_CONFIG': 'playwright.part-open.config.js',
                   'NADOC_PART_OPEN_SOURCE': str(source), 'NADOC_PART_OPEN_REPORT': str(report)}
            env.pop('NADOC_PART_OPEN_BASELINE', None)
            with report.with_suffix('.log').open('w') as stream:
                child = subprocess.Popen([sys.executable, str(ROOT / 'scripts/run_deformation_history_e2e.py')],
                                         cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
                try:
                    code = child.wait()
                except BaseException:
                    child.terminate()
                    child.wait()
                    raise
            timing = report / 'timing.json'
            measured = json.loads(timing.read_text()) if timing.exists() else {}
            result = {**inventory, 'repeat': repeat + 1, 'exit_code': code,
                'report': str(timing), **{key: measured.get(key) for key in
                    ('clickToReadyMs', 'clickToScreenshotMs', 'clickToSelectionConfirmedMs',
                     'renderer', 'originalUnchanged', 'failure')}}
            results.append(result)
            (output / 'summary.json').write_text(json.dumps(results, indent=2))
            print(json.dumps(result), flush=True)
    return int(any(row['exit_code'] != 0 for row in results))


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, interrupt)
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
