"""Isolated Corner T browser check; remove all disposable output in finally.

Inventory: workspace/autosaves/project histories, display and MD caches, browser
profiles, Vite cache, Playwright output, and viewer credentials. All live
in the fresh root. Native __e2e__ naming and global teardown
also remove authored workspace files after failures. Only the named review PNGs may
be copied to .development-artifacts; no design files are retained or published.
"""

import os
import argparse
from pathlib import Path
import shutil
import subprocess
import signal
import tempfile
from scripts.run_deformation_history_e2e import (
    storage_parent,
    browser_installation,
    stop_owned_processes,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--layout-only", action="store_true")
    args = parser.parse_args()
    browser_path = browser_installation()
    repo = Path(__file__).resolve().parents[1]
    root = Path(tempfile.mkdtemp(prefix="nadoc-join-t-", dir=storage_parent()))
    (root / ".owner-start").touch()
    for name in ("workspace", "tmp", "xdg-cache"):
        (root / name).mkdir()
    env = dict(
        os.environ,
        NADOC_T_JOIN_LAYOUT_ONLY="1" if args.layout_only else "0",
        NADOC_T_JOIN_E2E_ROOT=str(root),
        NADOC_HISTORY_E2E_ROOT=str(root),
        TMPDIR=str(root / "tmp"),
        XDG_CACHE_HOME=str(root / "xdg-cache"),
        NADOC_DISPLAY_CACHE_DIR=str(root / "display-cache"),
        PLAYWRIGHT_BROWSERS_PATH=browser_path,
        NADOC_WORKSPACE=str(root / "workspace"),
        NADOC_MD_PLAYBACK_CACHE_DIR=str(root / "md-cache"),
        NADOC_SMOKE_E2E_ROOT=str(root),
    )
    print(f"T Join browser scratch: {root}", flush=True)
    def interrupt(_signal, _frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupt)
    try:
        result = subprocess.run(
            ["just", "smoke"]
            if args.smoke
            else [
                "node",
                "node_modules/playwright/cli.js",
                "test",
                "--config",
                "playwright.join-t.config.js",
            ],
            cwd=repo if args.smoke else repo / "frontend",
            env=env,
            check=False,
        )
        evidence = repo / ".development-artifacts/corner-t-join-20261204"
        evidence.mkdir(exist_ok=True)
        for name in ("corner-t-preview.png", "corner-t-applied.png", "join-picking.png", "join-side-cluster.png", "join-side-face.png", "join-default-coloring.png", "join-placement-default.png", "join-arrangements.png", "honeycomb-routed.png", "honeycomb-saved-control.png"):
            for image in (root / "artifacts").rglob(name):
                shutil.copy2(image, evidence / name)
        return result.returncode
    finally:
        signal.signal(signal.SIGTERM, previous)
        stop_owned_processes(root)
        # Vite viewer credentials use TMPDIR and are covered by this root.
        shutil.rmtree(root)
        assert not root.exists()
        print(f"T Join scratch removed: {root}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
