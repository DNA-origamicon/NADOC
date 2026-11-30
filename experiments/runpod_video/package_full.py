"""Allowlisted application snapshot for a read-only remote rendering experiment."""
import hashlib
import json
from pathlib import Path
import tarfile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'.development-artifacts/runpod-video-full-package'
OUT.mkdir(exist_ok=False)
files=set()
for name in ('backend','frontend/src','frontend/public','frontend/trace_webgpu','tools'):
    for p in (ROOT/name).rglob('*'):
        if p.is_file() and not p.is_symlink() and not {'node_modules','__pycache__','.git','dist','build'}&set(p.parts):
            files.add(p)
for pattern in ('frontend/*.js','frontend/*.json','frontend/*.html','scripts/*.mjs','scripts/*.py','experiments/runpod_video/*.py','experiments/runpod_video/*.sh','experiments/runpod_video/*.mjs','experiments/peg_namd/*.py','experiments/peg_wall/*.py'):
    files.update(ROOT.glob(pattern))
for name in ('frontend/e2e/photo_runpod_video.spec.js','frontend/e2e/global-teardown.js',
             'frontend/e2e/project_artifact_cleanup.js','frontend/e2e/artifact-cleanup-reporter.js',
             'scripts/validation_guard.sh','pyproject.toml','uv.lock','README.md','workspace/Plasmonic_test.nadoc',
             'native/vr_viewer/src/annotation_glyph_shader.inc'):
    files.add(ROOT/name)
config=ROOT/'.development-artifacts/runpod-video-prep/experiment.json'
assert hashlib.sha256((ROOT/'workspace/Plasmonic_test.nadoc').read_bytes()).hexdigest()==json.loads(config.read_text())['source_sha256']
files.add(config)
manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
with tarfile.open(OUT/'application.tar.gz','w:gz') as archive:
    for p in sorted(files): archive.add(p,arcname=p.relative_to(ROOT))
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps({'files':len(files),'archive_bytes':(OUT/'application.tar.gz').stat().st_size,'source_unchanged':True}))
