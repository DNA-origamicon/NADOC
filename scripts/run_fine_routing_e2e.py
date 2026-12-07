"""Isolate editor/viewer timing, retain small receipts, always reap owned storage.

Inventory: fresh workspace/project/autosave data (__e2e__ names), browser profiles,
Vite/display/MD caches, credentials and Playwright output all live below scratch.
Only timing JSON and editor/viewer review PNGs are copied to the evidence folder.
The outer finally stops owned processes and removes scratch, including failures.
"""
import argparse
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import resource

from scripts.run_deformation_history_e2e import storage_parent, browser_installation, stop_owned_processes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--inputs', required=True, type=Path,
                        help='Output directory from benchmark_fine_routing --routed')
    parser.add_argument('--legacy-sync', action='store_true',
                        help='Diagnostic comparison with the previous concurrent refresh handler')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    repo = Path(__file__).resolve().parents[1]
    browser = browser_installation()
    root = Path(tempfile.mkdtemp(prefix='nadoc-fine-ui-', dir=storage_parent()))
    (root/'.owner-start').touch()
    for directory in ('workspace', 'tmp', 'xdg-cache'):
        (root/directory).mkdir()
    env = dict(os.environ, NADOC_T_JOIN_E2E_ROOT=str(root), NADOC_HISTORY_E2E_ROOT=str(root),
        NADOC_FINE_INPUT_DIR=str(args.inputs.resolve()), NADOC_FINE_LEGACY_SYNC=str(int(args.legacy_sync)),
        NADOC_WORKSPACE=str(root/'workspace'), NADOC_DISABLE_SESSION_CACHE='1',
        NADOC_DISPLAY_CACHE_DIR=str(root/'display'), NADOC_MD_PLAYBACK_CACHE_DIR=str(root/'md-cache'),
        XDG_CACHE_HOME=str(root/'xdg-cache'), TMPDIR=str(root/'tmp'), PLAYWRIGHT_BROWSERS_PATH=browser,
        NADOC_SHARE_AUTOSTART='0', NADOC_RUNPOD_AUTOCONNECT='0')
    print('Fine routing browser scratch:', root, flush=True)
    def interrupt(_signal, _frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupt)
    try:
        # Diagnostic failures must not leave system-managed core dumps outside
        # the owned scratch tree. This launcher is Linux-only like its servers.
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        return subprocess.run(['node', 'node_modules/playwright/cli.js', 'test', '--config', 'playwright.fine-routing.config.js'],
            cwd=repo/'frontend', env=env, check=False).returncode
    finally:
        signal.signal(signal.SIGTERM, previous)
        stop_owned_processes(root)
        for file in [*root.glob('*-timings.json'), *root.glob('*-geometry-profile.json'),
                     *root.glob('server-stacks.txt'), *root.glob('artifacts/**/*-cadnano.png'), *root.glob('artifacts/**/*-viewer.png')]:
            shutil.copy2(file, args.output/file.name)
        shutil.rmtree(root)
        assert not root.exists()
        (args.output/'cleanup.txt').write_text(f'Removed owned scratch and stopped owned servers: {root}\n')
        print('Fine routing scratch removed:', root, flush=True)


if __name__ == '__main__':
    raise SystemExit(main())
