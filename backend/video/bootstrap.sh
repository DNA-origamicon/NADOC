#!/usr/bin/env bash
set -euo pipefail
# Same-host profiling: eight native threads outperform two or sixteen. Reserve
# CPU capacity for the browser/backend; controller requests at least 16 vCPUs.
export NADOC_OPTIX_THREADS="${NADOC_OPTIX_THREADS:-8}"
phase() {
  python3 - "$1" <<'PY_PHASE'
import json,os,sys,time
p='/workspace/video-job/progress.json'
with open(p+'.tmp','w') as f:json.dump({'status':'installing','completed_frames':0,'detail':sys.argv[1],'updated_at':time.time()},f)
os.replace(p+'.tmp',p)
PY_PHASE
}
phase 'Installing system graphics and video libraries'
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
apt-get update
apt-get install -y --no-install-recommends g++ python3.12-venv curl xz-utils ca-certificates ffmpeg libvulkan1 libegl1 libgles2 libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libsm6 libice6 libgomp1
python3.12 -m venv .setup-venv
.setup-venv/bin/pip install uv==0.10.9
export PATH="$PWD/.setup-venv/bin:$PATH"
mkdir -p .runtime
cd .runtime
curl -fL --retry 2 -O https://nodejs.org/dist/v24.14.0/node-v24.14.0-linux-x64.tar.xz
curl -fL --retry 2 -O https://nodejs.org/dist/v24.14.0/SHASUMS256.txt
python3.12 - <<'PY'
import hashlib
from pathlib import Path
name='node-v24.14.0-linux-x64.tar.xz'
expected=next(line.split()[0] for line in Path('SHASUMS256.txt').read_text().splitlines() if line.endswith('  '+name))
assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==expected
PY
tar -xf node-v24.14.0-linux-x64.tar.xz
cd ..
export PATH="$PWD/.runtime/node-v24.14.0-linux-x64/bin:$PATH"
phase 'Installing locked application dependencies'
uv sync --frozen --no-dev
phase 'Installing EM solver'
uv venv --python 3.12 "$HOME/.local/share/nadoc/engines/em/.venv"
uv pip install --python "$HOME/.local/share/nadoc/engines/em/.venv/bin/python" miepy==1.1.0 threadpoolctl==3.6.0
phase 'Building compiled Smooth EM kernels'
uv run python scripts/build_smooth_em.py
export NADOC_EM_NATIVE=required
phase 'Installing native OptiX renderer'
uv run python scripts/setup_optix_renderer.py
phase 'Installing browser renderer'
npm --prefix frontend ci --no-audit --no-fund
(cd frontend && npx playwright install --with-deps chromium)
exec node backend/video/worker.mjs /workspace/video-job
