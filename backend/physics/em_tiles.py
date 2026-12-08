"""Bounded spatial partitions of a field volume, never partitions of particle coupling."""
import itertools
import numpy as np

from backend.physics.em_sampling_policy import MAX_SPACING_NM

TILE_CELLS = 24
TILE_SAMPLES = 131072


def field_tiles(lower, upper, resolution):
    """Align tile faces to the global quality lattice; no sparse fallback."""
    lower, upper = np.asarray(lower), np.asarray(upper)
    counts = np.maximum(1, np.ceil((upper - lower) / MAX_SPACING_NM[resolution]).astype(int))
    tile_count = int(np.prod(np.ceil(counts / TILE_CELLS)))
    if tile_count > 16384:
        raise ValueError(f'This field requires {tile_count:,} tiles; the current job limit is 16,384. Reduce field extent.')
    width = (upper - lower) / counts
    for start in itertools.product(*(range(0, int(n), TILE_CELLS) for n in counts)):
        start = np.array(start)
        end = np.minimum(counts, start + TILE_CELLS)
        yield lower + start * width, lower + end * width, end - start


def sample_tile(centers, radii, thicknesses, lower, upper, counts, resolution, strategy, sample):
    if strategy == 'uniform':
        axes = [np.linspace(lo, hi, int(n) + 1) for lo, hi, n in zip(lower, upper, counts)]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
        values, outside = sample(points)
        return dict(shape=(counts + 1).tolist(), intensity=values, outside=outside,
                    sampling={'layout': 'uniform', 'sample_count': len(points)}), points
    from backend.physics.em_sampling import adaptive_grid
    from backend.physics.em_field_sampling import refine_field
    points, sizes, info = adaptive_grid(centers, radii, thicknesses, lower, upper, resolution,
                                       sample_budget=TILE_SAMPLES // 8)
    values, outside = sample(points)
    if strategy == 'field_adaptive':
        points, sizes, values, outside, refinement = refine_field(
            points, sizes, values, outside, sample, resolution, centers=centers, sample_budget=TILE_SAMPLES)
        info.update(refinement)
    # Exact shared face samples close interpolation hulls between tiles. These
    # are nodal display samples, not partition cells with fictitious volume.
    axes = [np.linspace(lo, hi, int(n) + 1) for lo, hi, n in zip(lower, upper, counts)]
    faces = []
    for axis in range(3):
        for edge in (lower[axis], upper[axis]):
            face_axes = [np.array([edge]) if a == axis else axes[a] for a in range(3)]
            faces.append(np.stack(np.meshgrid(*face_axes, indexing='ij'), axis=-1).reshape(-1, 3))
    boundary = np.unique(np.concatenate(faces), axis=0)
    boundary_values, boundary_outside = sample(boundary)
    info['boundary_sample_count'] = len(boundary)
    return dict(interpolation_boundary={'positions_nm': boundary.tolist(), 'intensity': boundary_values.tolist(),
                                       'outside': boundary_outside.tolist()}, shape=[len(points)], sample_positions_nm=points, cell_sizes_nm=sizes,
                intensity=values, outside=outside, sampling=info), points
