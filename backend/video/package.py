"""Allowlisted application runtime. No credentials, user workspace or simulations."""
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[2]


def bundle(destination):
    files = set()
    for name in ('backend', 'frontend/src', 'frontend/public', 'frontend/trace_webgpu', 'tools', 'native/smooth_em', 'native/surface_motion', 'native/dedicated_renderer'):
        files.update(p for p in (ROOT/name).rglob('*') if p.is_file() and not p.is_symlink()
                     and not {'node_modules', '__pycache__', '.git', 'dist', 'build'} & set(p.parts))
    for pattern in ('frontend/*.js', 'frontend/*.json', 'frontend/*.html', 'scripts/*.py', 'scripts/*.mjs',
                    'backend/video/*.mjs', 'backend/video/*.sh', 'experiments/peg_namd/*.py', 'experiments/peg_wall/*.py'):
        files.update(ROOT.glob(pattern))
    files.update(ROOT/p for p in ('pyproject.toml', 'uv.lock', 'README.md', 'native/vr_viewer/src/annotation_glyph_shader.inc'))
    with tarfile.open(destination, 'w:gz') as archive:
        for p in sorted(files):
            archive.add(p, arcname=p.relative_to(ROOT))
