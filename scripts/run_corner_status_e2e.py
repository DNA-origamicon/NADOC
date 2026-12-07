"""Reopen read-only HC inputs in an isolated real app and review status layout.

Inventory: exact input copies (__e2e__ filenames), workspace/project/autosaves,
browser profiles, caches, credentials and all Playwright files stay under a fresh
owned root. Finally stops owned processes and deletes that root on every exit.
Only compact receipts and temporary review screenshots leave it; prune screenshots
after inspection. Original user files are hashed before and after.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import tempfile

from scripts.run_deformation_history_e2e import storage_parent, browser_installation, stop_owned_processes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--sources', nargs=2, required=True, type=Path)
    parser.add_argument('--expected-statuses', nargs=2, choices=['complete', 'issues'],
                        default=['complete', 'complete'])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    browser = browser_installation()
    root = Path(tempfile.mkdtemp(prefix='nadoc-corner-status-ui-', dir=storage_parent()))
    (root/'.owner-start').touch()
    for name in ('workspace', 'tmp', 'xdg-cache'):
        (root/name).mkdir()
    inputs = []
    env = dict(os.environ, NADOC_T_JOIN_E2E_ROOT=str(root), NADOC_HISTORY_E2E_ROOT=str(root),
        NADOC_WORKSPACE=str(root/'workspace'), NADOC_DISABLE_SESSION_CACHE='1',
        NADOC_DISPLAY_CACHE_DIR=str(root/'display'), NADOC_MD_PLAYBACK_CACHE_DIR=str(root/'md-cache'),
        XDG_CACHE_HOME=str(root/'xdg-cache'), TMPDIR=str(root/'tmp'), PLAYWRIGHT_BROWSERS_PATH=browser,
        NADOC_CORNER_STATUS_EXPECTED=','.join(args.expected_statuses),
        NADOC_SHARE_AUTOSTART='0', NADOC_RUNPOD_AUTOCONNECT='0')
    def interrupt(_signal, _frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupt)
    print('Corner status scratch:', root, flush=True)
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        for i, source in enumerate(args.sources, 1):
            raw = source.read_bytes()
            inputs.append({'path': str(source), 'sha256': hashlib.sha256(raw).hexdigest()})
            (root/'workspace'/f'__e2e__corner_status_HC{i}.nadoc').write_bytes(raw)
        return subprocess.run(['node', 'node_modules/playwright/cli.js', 'test', '--config', 'playwright.corner-status.config.js'],
            cwd=Path(__file__).resolve().parents[1]/'frontend', env=env, check=False).returncode
    finally:
        signal.signal(signal.SIGTERM, previous)
        stop_owned_processes(root)
        for p in [*root.glob('artifacts/**/corner-status-*.png'), *root.glob('corner-status-*.json')]:
            shutil.copy2(p, args.output/p.name)
        shutil.rmtree(root)
        unchanged = all(hashlib.sha256(Path(i['path']).read_bytes()).hexdigest()==i['sha256'] for i in inputs)
        (args.output/'cleanup.json').write_text(json.dumps({'scratch': str(root), 'scratch_removed': not root.exists(),
            'sources': inputs, 'sources_unchanged': unchanged}, indent=2)+'\n')
        assert not root.exists() and unchanged
        print('Removed owned Corner status scratch and servers:', root, flush=True)


if __name__ == '__main__':
    raise SystemExit(main())
