"""Prepared-job VRAM forecast without launching dynamics or changing the job."""
import json
import math
from functools import lru_cache

from fastapi import HTTPException
from pydantic import BaseModel, Field

from backend.core.oxdna_vram import estimate_vram, read_configuration


class VramPreviewRequest(BaseModel):
    oxdna_job_id: str | None = Field(None, pattern=r'^[A-Za-z0-9_-]+$')
    engine_variant: str = 'auto'
    memory_stages: list[dict] | None = Field(None, max_length=64)


def temperature_k(value):
    text = str(value).strip().upper()
    number = float(text[:-1] if text.endswith(('K', 'C')) else text)
    result = number + 273.15 if text.endswith('C') else number if text.endswith('K') else number*3000
    if not math.isfinite(result) or result <= 0:
        raise ValueError('Invalid temperature')
    return result


@lru_cache(maxsize=8)
def _configuration(path, mtime, size):
    return read_configuration(path)


def preview(req):
    if not req.oxdna_job_id:
        return {'available': False, 'reason': 'Prepare the job to estimate VRAM from its actual particle configuration.'}
    from backend.api.routes_oxdna import _workspace
    from backend.core.oxdna_job import OxdnaJob
    from backend.core.oxdna_runner import find_oxdna, oxdna_build_flavor
    try:
        job = OxdnaJob.load(req.oxdna_job_id, _workspace())
    except FileNotFoundError as exc:
        raise HTTPException(404, 'oxDNA job not found') from exc
    directory = job.job_dir(_workspace())
    try:
        stages = req.memory_stages if req.memory_stages is not None else json.loads((directory/'stages_spec.json').read_text())
        if not stages or any(s.get('backend') not in ('CPU', 'CUDA') for s in stages):
            return {'available': False, 'reason': 'A resolved CPU/CUDA stage plan is required.'}
        stages = [s for s in stages if s.get('backend') == 'CUDA']
        if not stages:
            return {'available': True, 'estimated_peak_mib': 0, 'planning_mib': 0,
                    'label': 'CPU-only protocol; no CUDA allocation', 'scope': 'cpu'}
        unsupported = any(
            s.get('backend_precision', 'mixed') != 'mixed'
            or s.get('use_edge', True) is not True
            or s.get('CUDA_list', 'verlet') != 'verlet'
            or s.get('cells_auto_optimisation', True) is not True
            or s.get('verlet_skin', .2) != .2
            or s.get('max_density_multiplier', 3) != 3
            or s.get('CUDA_sort_every', 0) != 0
            or s.get('use_barostat', False)
            for s in stages)
        if unsupported:
            return {'available': False, 'reason': 'The CUDA memory settings differ from the calibrated allocation model.'}
        if any(s.get('interaction_type', s.get('interaction', 'DNA2')) != 'DNA2' for s in stages):
            return {'available': False, 'reason': 'VRAM calibration currently covers DNA2, not hybrid/protein/RNA models.'}
        if req.engine_variant not in ('auto', 'upstream'):
            return {'available': False, 'reason': f'The {req.engine_variant} engine build is not covered by this VRAM calibration.'}
        with (directory/'topology.top').open() as stream:
            n = int(next(stream).split()[0])
        if n > 250000:
            return {'available': False, 'reason': 'This system exceeds the bounded interactive VRAM calibration range.'}
        conf = directory/'conf.dat'
        stat = conf.stat()
        positions, box = _configuration(str(conf), stat.st_mtime_ns, stat.st_size)
        with (directory/'topology.top').open() as stream:
            n = int(next(stream).split()[0])
            pure_dna = all(len(row.split()) >= 4 and row.split()[1] in {'A', 'C', 'G', 'T'} for row in stream if row.strip())
        if len(positions) != n or not pure_dna:
            return {'available': False, 'reason': 'VRAM calibration requires matching pure-DNA topology and configuration.'}
        estimates = [estimate_vram(positions, box, temperature_k=temperature_k(s.get('temperature', '296K')),
                     salt_m=float(s.get('salt_concentration', .5)), external_forces=bool(s.get('external_forces')))
                     for s in stages]
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
        return {'available': False, 'reason': f'Cannot estimate this prepared configuration: {exc}'}
    result = max(estimates, key=lambda r: r['planning_mib'])
    binary = find_oxdna()
    flavor = oxdna_build_flavor(binary) if binary else 'unknown'
    result.update(n_particles=n, job_id=job.job_id, source='prepared configuration',
                  build_flavor=flavor, scope='upstream-reference',
                  label='Upstream CUDA reference; target build/device may differ')
    if flavor == 'upstream':
        result['label'] = 'Upstream CUDA forecast; calibrated on RTX 3080 Ti'
    return result
