#!/usr/bin/env bash
# Execute in the isolated application directory of the exact owned GPU pod.
set -euo pipefail
apt-get update
apt-get install -y --no-install-recommends curl xz-utils ca-certificates libvulkan1 vulkan-tools libegl1 libgles2
python3.12 -m venv .setup-venv
.setup-venv/bin/pip install uv==0.10.9
export PATH="$PWD/.setup-venv/bin:$PATH"
# Match the local Node version, checking the official distribution checksum.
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
uv sync --frozen --no-dev
uv venv --python 3.12 "$HOME/.local/share/nadoc/engines/em/.venv"
uv pip install --python "$HOME/.local/share/nadoc/engines/em/.venv/bin/python" miepy==1.1.0 threadpoolctl==3.6.0
npm --prefix frontend ci --no-audit --no-fund
cd frontend
npx playwright install --with-deps chromium
cd ..
printf 'READY\n' > full-runtime-ready
