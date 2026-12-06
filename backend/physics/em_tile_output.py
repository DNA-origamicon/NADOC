"""Write solved tiles one at a time; retain only a scalar summary across tiles."""
import hashlib
import json
import time
import numpy as np

from backend.physics.em_sampling_policy import MAX_SPACING_NM
from backend.physics.em_tiles import sample_tile


def evaluate_tiles(tiles, sample, centers, radii, thicknesses, resolution, strategy, sink, progress,
                   *, workers=1, transform=None, payload, origin, basis, lower, upper, shell, gaps, order, error, started, solver_version, metadata):
    from backend.physics.em_analysis import GOLD_TABLE, gold_permittivity
    eps = gold_permittivity(payload.get('wavelength_nm', 520))
    common = dict(**metadata, gold_epsilon=[eps.real, eps.imag], gold_table_sha256=hashlib.sha256(GOLD_TABLE.read_bytes()).hexdigest(),
        solver_option=payload.get('solver', 'multipole'), compute_backend=payload.get('compute_backend', 'cpu'),quantity='|E_total|²/|E_incident|²', inputs=payload,
        source_sha256=hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        solver=f'MiePy {solver_version} generalized multiparticle Mie',
        wavelength_nm=payload.get('wavelength_nm', 520), medium_index=1.333,
        origin_nm=origin.tolist(), basis=basis.tolist(), dna_shell=shell,
        gap_nm=min(gaps) if gaps else None, multipole_order=order, probe_relative_error=error,
        polarization_world=basis[0 if payload.get('polarization', 'parallel') == 'parallel' else 1].tolist(),
        propagation_world=basis[2].tolist())
    field_started = time.monotonic()
    count = 0
    peak = -1.
    peak_position = None
    limited = False
    descriptors = [None] * len(tiles)
    peak_tile = len(tiles)
    completed = 0
    from backend.physics.em_tile_pipeline import bounded_tiles
    def calculate(item):
        index, (lo, hi, shape) = item
        progress(stage=f'Sampling tile {index + 1} of {len(tiles)}', completed=index, total=len(tiles))
        tile, points = sample_tile(centers, radii, thicknesses, lo, hi, shape, resolution, strategy,
                                   lambda points: sample(points, label=f'Tile {index + 1}/{len(tiles)}'))
        if transform is not None:
            tile = transform(tile, index)
        return index, lo, hi, tile, points
    for index, lo, hi, tile, points in bounded_tiles(calculate, enumerate(tiles), workers):
        values = tile['intensity']
        if not np.isfinite(values).all():
            raise ValueError('Non-finite electric field encountered. No field map was published.')
        best = int(np.argmax(values))
        if values[best] > peak or (values[best] == peak and index < peak_tile):
            peak_tile = index
            peak = float(values[best])
            peak_position = (origin + points[best] @ basis).tolist()
        count += len(values)
        descriptors[index] = {'lower_nm': lo.tolist(), 'upper_nm': hi.tolist(), 'sample_count': len(values)}
        limited |= tile['sampling'].get('budget_limited', False) or tile['sampling'].get('field_refinement', {}).get('limit_reached', False)
        progress(stage=f'Saving tile {index + 1} of {len(tiles)}', completed=index, total=len(tiles))
        sink({**common, **tile, 'lower_nm': lo.tolist(), 'upper_nm': hi.tolist(),
              'tile_upper_inclusive': (hi == upper).tolist()}, index)
        completed += 1
        progress(stage=f'Sampled {count:,} points', completed=completed, total=len(tiles))
    return {**common, 'lower_nm': lower.tolist(), 'upper_nm': upper.tolist(),
        'tile_workers': workers, 'shape': [count], 'tiles': descriptors, 'tile_count': len(tiles), 'peak_intensity': peak, 'peak_position_nm': peak_position,
        'elapsed_seconds': time.monotonic() - started,
        'timing_seconds': {**metadata['timing_seconds'], 'field_tiles': time.monotonic() - field_started},
        'sampling': {'layout': 'tiled', 'strategy': strategy, 'sample_count': count,
                     'maximum_base_spacing_nm': MAX_SPACING_NM[resolution], 'particle_count': len(centers),
                     'budget_limited': bool(limited), 'density_policy': 'physical-spacing-tiled-v1'},
        'assumptions': ['All particles share one coupled full-wave solution; spatial tiles only bound field sampling memory.',
                        'Metal interiors and a 0.05 nm margin are masked.',
                        'Adaptive error indicators are tile-local; compare resolutions before interpreting sampled peaks.',
                        '1% multipole probe convergence does not certify grid convergence.']}
