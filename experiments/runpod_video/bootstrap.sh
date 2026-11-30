#!/usr/bin/env bash
# Run only inside the explicitly owned Ubuntu 24.04 GPU pod, from the staged
# allowlisted image/ directory. Does not provision pods or install SSH keys.
set -euo pipefail
command -v nvidia-smi >/dev/null
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
apt-get update
apt-get install -y --no-install-recommends python3.12-venv libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libsm6 libice6 libgomp1
python3.12 -m venv .venv
.venv/bin/pip install fastapi==0.135.1 uvicorn==0.41.0 psutil==7.2.2
.venv/bin/python scripts/setup_optix_renderer.py
.venv/bin/python - <<'PYINFO'
import json, platform, subprocess
from pathlib import Path
import psutil
Path('runtime.json').write_text(json.dumps({
    'platform': platform.platform(), 'python': platform.python_version(),
    'logical_cpus': psutil.cpu_count(), 'host_ram_bytes': psutil.virtual_memory().total,
    'gpu': subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version,memory.total', '--format=csv,noheader'], text=True).strip(),
}, indent=2))
PYINFO
exec .venv/bin/python -m uvicorn experiments.runpod_video.service:app --host 127.0.0.1 --port 8010
