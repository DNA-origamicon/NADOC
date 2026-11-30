"""Capture an active Appearance profile and prepare a bounded, read-only experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='New local preparation directory')
    parser.add_argument('--width', type=int, default=1920)
    parser.add_argument('--height', type=int, default=1080)
    args = parser.parse_args()
    if min(args.width, args.height) <= 0 or max(args.width, args.height) > 1920:
        parser.error('Use positive dimensions up to 1920 for this bounded pilot')
    status = json.loads(subprocess.check_output(
        ['node', 'scripts/viewer_test.mjs', 'inspect'], cwd=ROOT, text=True))
    appearance = status.get('appearance', {})
    if not status.get('design', {}).get('name') or not appearance.get('active'):
        raise SystemExit('Open Plasmonic_test.nadoc and activate the intended Appearance profile before capture.')
    # Fail instead of quietly benchmarking a different document/profile.
    if 'plasmonic' not in status['design']['name'].lower():
        raise SystemExit('Connected viewer is not the Plasmonic design.')
    source = ROOT / 'workspace/Plasmonic_test.nadoc'
    raw = source.read_bytes()
    design = json.loads(raw)
    if status['design'].get('id') != design.get('id'):
        raise SystemExit('Connected viewer does not match the saved source document ID.')
    animation = next(a for a in design['animations'] if a['name'] == 'animation 1')
    if animation['fps'] != 30:
        raise SystemExit('Animation timing changed; review the three-frame sample before proceeding.')
    config = {
        'source_sha256': hashlib.sha256(raw).hexdigest(), 'animation_id': animation['id'],
        'width': args.width, 'height': args.height, 'start_frame': 45,
        'appearance': appearance['settings'],
        'em': {'shell': {'model': 'none'}, 'sampling': 'field_adaptive', 'resolution': 33,
               'solver': 'multipole', 'polarization': 'parallel', 'wavelength_nm': 520},
        'overlay': {'mode': 'smooth', 'minimum': 3, 'lighting': 'glow', 'opacity': 1},
        'scope': 'Native OptiX on local GPU versus RunPod; local composition and WebM encoding',
    }
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'experiment.json').write_text(json.dumps(config, indent=2) + '\n')
    (args.output / 'viewer.json').write_text(json.dumps(status, indent=2) + '\n')
    # Explicit allowlist: Docker must never receive the repository/workspace as context.
    context = args.output / 'image'
    paths = ['scripts/setup_optix_renderer.py', 'backend/api/routes_optix_export.py',
             'experiments/runpod_video/service.py', 'experiments/runpod_video/Dockerfile',
             'experiments/runpod_video/bootstrap.sh']
    paths += [str(p.relative_to(ROOT)) for p in (ROOT / 'backend/rendering').glob('*.py')]
    for name in paths:
        dest = context / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    print(args.output / 'experiment.json')


if __name__ == '__main__':
    main()
