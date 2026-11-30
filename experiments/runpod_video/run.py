"""Run the prepared pilot against local OptiX or an existing SSH tunnel; never rents a pod."""
import argparse
import os
from pathlib import Path
import subprocess
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--output', type=Path, required=True, help='New evidence directory on configured result storage')
    parser.add_argument('--tunnel', help='Existing loopback SSH forward, e.g. http://127.0.0.1:8010')
    parser.add_argument('--capture-dedicated', action='store_true', help='Capture a local dedicated renderer package with the baseline')
    parser.add_argument('--capture-only', action='store_true', help='Prepare a dedicated package without tracing baseline frames')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output must not already exist')
    with tempfile.TemporaryDirectory(prefix='nadoc-video-workspace-', dir=os.environ.get('NADOC_TEST_SCRATCH_ROOT')) as workspace:
        env = {**os.environ, 'NADOC_WORKSPACE': workspace, 'NADOC_RUNPOD_AUTOCONNECT': '0',
               'TMPDIR': workspace, 'NADOC_TEST_SCRATCH_ROOT': workspace, 'NADOC_RENDER_SCRATCH_ROOT': workspace,
               'NADOC_VIDEO_EXPERIMENT': str(args.config.resolve(strict=True)),
               'NADOC_VIDEO_OUTPUT': str(args.output.resolve())}
        if args.capture_only: env['NADOC_VIDEO_CAPTURE_ONLY']='1'
        env.pop('NADOC_OPTIX_TUNNEL', None)
        if args.tunnel:
            env['NADOC_OPTIX_TUNNEL'] = args.tunnel
        subprocess.run(['scripts/validation_guard.sh', 'npm', '--prefix', 'frontend', 'run',
                        'test:e2e', '--', 'dedicated_render_capture.spec.js' if args.capture_dedicated or args.capture_only else 'photo_runpod_video.spec.js', '--workers=1'],
                       cwd=ROOT, env=env, check=True)
        if args.capture_dedicated or args.capture_only:
            shutil.copyfile(ROOT/'native/dedicated_renderer/THREE_LICENSE.txt', args.output/'THREE_LICENSE.txt')


if __name__ == '__main__':
    main()
