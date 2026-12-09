"""Geometry-aware upstream CUDA DNA2 memory model, calibrated separately from NAMD.

Allocation equations follow oxDNA 8028cf33 CUDASimpleVerletList. Process overhead
is measured on RTX 3080 Ti; the planning allowance is a policy margin, not a CI.
Unsupported models/builds return unavailable, never a zero-memory fit claim.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

MIB = 1024**2


def read_configuration(path):
    with Path(path).open() as stream:
        next(stream)
        box = [float(v) for v in next(stream).split('=', 1)[1].split()]
        next(stream)
        positions = np.loadtxt(stream, usecols=(0, 1, 2), ndmin=2)
    return positions, box


def upstream_buffers(positions, box, *, temperature_k=296, salt_m=0.5,
                     verlet_skin=0.2, external_forces=False):
    """Predict initial dense cell/neighbor/edge capacities in mixed precision.

    Count spatial occupancy with CUDA's periodic float32 cell indexing. This is
    essential: equal-sized rods and compact bundles allocate very differently.
    """
    p = np.asarray(positions, dtype=np.float32)
    b = np.asarray(box, dtype=np.float32)
    n = len(p)
    if (p.shape != (n, 3) or n < 2 or b.shape != (3,) or not np.isfinite(p).all()
            or not np.isfinite(b).all() or (b <= 0).any()
            or not all(math.isfinite(v) and v > 0 for v in (temperature_k, salt_m, verlet_skin))):
        raise ValueError('Invalid oxDNA configuration or conditions')
    # DNA2 default grooving and Debye-Huckel cutoff (RHIGH=3*lambda, RC=4.5*lambda).
    backbone = 2 * math.hypot(.3400, .3408)
    rcut = max(backbone + .711879214356, .8 + .783775,
               backbone + 4.5 * .3616455 * math.sqrt(temperature_k / 300 / salt_m))
    rverlet = np.float32(rcut + 2 * verlet_skin)
    factor = np.float32((2.0 * n / float(np.prod(b))) ** (1/3))
    sides = np.minimum(np.maximum(3, np.floor(b/rverlet)), np.ceil(factor*b)).astype(np.int64)
    fractions = p/b - np.floor(p/b)
    indices = (fractions * np.float32(1 - np.finfo(np.float32).eps) * sides).astype(np.int64)
    keys = (indices[:,2] * sides[1] + indices[:,1]) * sides[0] + indices[:,0]
    _, counts = np.unique(keys, return_counts=True)
    observed = int(counts.max())
    capacity = max(5, 3*observed)
    if capacity > n:
        capacity = n+1
    neighbors = min(int(4 * math.pi * capacity / 3), n-1)
    cells = int(np.prod(sides))
    cell_bytes = 4*cells*(1+capacity)
    neighbor_edge_bytes = 12*n*neighbors + 8*n + 4
    return {'n_particles': n, 'cells': cells, 'cell_sides': sides.tolist(),
            'observed_max_cell': observed, 'cell_capacity': capacity,
            'neighbor_capacity': neighbors, 'cutoff': rcut,
            'cell_mib': cell_bytes/MIB, 'neighbor_edge_mib': neighbor_edge_bytes/MIB,
            'core_mib': 256*n/MIB, 'external_force_mib': 1200*n/MIB if external_forces else 0,
            'buffers_mib': (cell_bytes+neighbor_edge_bytes+(256+1200*external_forces)*n)/MIB}


def estimate_vram(positions, box, *, temperature_k=296, salt_m=.5, external_forces=False):
    """Initial-configuration process forecast plus explicitly heuristic headroom."""
    buffers = upstream_buffers(positions, box, temperature_k=temperature_k,
                               salt_m=salt_m, external_forces=external_forces)
    peak = buffers['buffers_mib'] + 256
    allowance = max(512, math.ceil((1.25*peak + 128)/64)*64)
    return {'available': True, 'model': 'oxdna-upstream-dna2-mixed-v1',
            'estimated_peak_mib': round(peak, 1), 'planning_mib': allowance,
            'buffers': buffers,
            'within_particle_range': 512 <= len(positions) <= 32768,
            'conditions_measured': (temperature_k, salt_m) in ((296,.5), (358.15,.5), (296,.15)),
            'assumptions': 'DNA2, CUDA mixed precision, edge lists, automatic cells, skin 0.20, density multiplier 3, no Hilbert sorting',
            'margin': '25% plus 128 MiB, rounded up to 64 MiB; minimum 512 MiB. Planning margin, not a confidence interval.',
            'note': 'Initial-configuration forecast calibrated on RTX 3080 Ti; allocation growth, other builds and device/driver overhead can differ.'}
