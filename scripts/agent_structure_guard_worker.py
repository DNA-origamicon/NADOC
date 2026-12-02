"""Deadline-bound independent agent publication audit; no recovery-based proof."""
import json
import os
from pathlib import Path
import subprocess
import sys

AUDIT_SECONDS = 180
MAX_AUDIT_SECONDS = 1800


def audit_seconds(design):
    """Budget serial numerical replay by recorded work, with a hard deadline."""
    from backend.core.part_history_proof import command_rows
    numerical = {'nanoparticle-attach-overhang', 'nanoparticle-bound-move',
                 'nanoparticle-connection-relax'}
    count = sum(kind in numerical or params.get('placement_engine') is not None
                for _, kind, params in command_rows(design, 2000))
    return min(MAX_AUDIT_SECONDS, AUDIT_SECONDS + 60 * count)


def bounded_audit(design, *, document=True):
    from backend.core.part_document_io import check_text
    from experiments.recorded_review_process import ProcessRequired
    raw = check_text(design.model_dump_json())
    deadline = audit_seconds(design)
    env = dict(os.environ)
    env.update({key: '1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')})
    try:
        result = subprocess.run([sys.executable, '-m', __name__, 'document' if document else 'part'],
            input=raw, text=True, capture_output=True, timeout=deadline,
            cwd=Path(__file__).resolve().parents[1], env=env)
    except subprocess.TimeoutExpired as exc:
        raise ProcessRequired(f'Independent numerical audit exceeded its {deadline} second allowance') from exc
    try:
        report = json.loads(result.stdout)
    except ValueError as exc:
        raise ProcessRequired('Independent audit worker failed: ' + result.stderr[-2000:]) from exc
    if (not isinstance(report, dict) or result.returncode or report.get('status') != 'verified'
            or report.get('physical_reference_checked') is not True
            or report.get('recovery_snapshots_used') is not False):
        raise ProcessRequired(report.get('error', 'Independent audit failed') if isinstance(report, dict) else 'Invalid audit receipt')
    return report


def main():
    from contextlib import redirect_stdout
    from backend.core.part_document_io import MAX_DOCUMENT_BYTES
    from backend.core.models import Design
    from backend.api.part_evaluation_worker import native_thread_limit
    from backend.api.part_proof_commands import execute_long
    from scripts.agent_structure_guard import _audit
    try:
        raw = sys.stdin.buffer.read(MAX_DOCUMENT_BYTES + 1)
        if len(raw) > MAX_DOCUMENT_BYTES:
            raise ValueError('Independent audit input exceeds the document allowance')
        design = Design.model_validate_json(raw)
        with native_thread_limit(), redirect_stdout(sys.stderr):
            result = _audit(design, document=sys.argv[1] == 'document', executor=execute_long)
        print(json.dumps(result))
    except Exception as exc:
        print(json.dumps({'error': str(exc)}))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
