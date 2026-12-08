"""oxDNA GPU discovery: untested is eligible, not a compatibility failure.

NAMD's cost/performance shortlist must not limit a source-built oxDNA engine.
The real compute capability is probed after allocation, before any build/stage.
"""
import json
import re
from pathlib import Path
from backend.core.runpod_script import GPU_TYPES, GpuType


def smoke_results(path=None):
    """Dated small-model evidence, never a device allowlist or full-job certificate."""
    path = path or Path(__file__).with_name('oxdna_gpu_smoke.json')
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or not isinstance(data.get('results'), list):
        return {}
    from backend.core.runpod_oxdna import OXDNA_REV
    return {row['gpu']: row for row in data['results']
            if isinstance(row, dict) and isinstance(row.get('gpu'), str)
            and row.get('status') == 'passed' and row.get('source_revision') == OXDNA_REV}


def catalog(stock=None):
    known = {g.key: g for g in GPU_TYPES}
    # Keep the previously supported H200 visible even when live discovery is offline.
    known.setdefault('NVIDIA H200', GpuType('NVIDIA H200', 'H200', 141*1024, 0, 'sm_90'))
    for key, entry in (stock or {}).items():
        prior = known.get(key)
        known[key] = GpuType(key, entry.get('display') or (prior.label if prior else key),
            int(float(entry.get('vram_gb') or ((prior.vram_mb/1024) if prior else 0))*1024),
            float(entry.get('on_demand') or (prior.usd_per_hour if prior else 0)),
            prior.sm if prior else 'auto')
    return tuple(known.values())


def compute_arch(text):
    """Parse native `nvidia-smi --query-gpu=compute_cap` output, never guess by name."""
    capabilities = [line.strip() for line in text.splitlines() if line.strip()]
    if not capabilities or not all(re.fullmatch(r'\d{1,2}\.\d', c) for c in capabilities):
        raise ValueError('GPU did not report a valid CUDA compute capability')
    if len(set(capabilities)) != 1:
        raise ValueError('Mixed CUDA architectures require explicit device selection')
    return capabilities[0].replace('.', '')
