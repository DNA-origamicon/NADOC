"""Bounded surface-distance octree sampling, independent of the Maxwell solution.

Leaves partition the entire box. Values are point samples at cell centers, not
cell averages; cell volumes are supplied for downstream spatial weighting.
"""
import heapq
import itertools

import numpy as np

from backend.physics.em_sampling_policy import MAX_SAMPLES, density_shape, refinement_budget


def adaptive_grid(centers, radii, thicknesses, lower, upper, resolution, *, refine_gaps=True, sample_budget=None):
    centers, radii = np.asarray(centers), np.asarray(radii)
    lower, upper = np.asarray(lower), np.asarray(upper)
    seed_shape, spacing = density_shape(lower, upper, resolution)
    seed_count = int(np.prod(seed_shape))
    budget = refinement_budget(resolution, len(centers), seed_count) if sample_budget is None else max(seed_count, sample_budget)
    floor = .25 * 33 / resolution
    coarse = spacing
    offsets = np.array(list(itertools.product((-1, 1), repeat=3)))
    heaps, serial = [[] for _ in centers], itertools.count()
    splits = np.zeros(len(centers), dtype=int)
    leaf_count = 0

    def insert(cell_centers, size, depth):
        distance = np.linalg.norm(cell_centers[:, None, :] - centers[None, :, :], axis=2)
        diagonal = np.linalg.norm(size) / 2
        # Do not spend the budget subdividing cells entirely inside masked metal.
        interior = np.any(distance + diagonal <= radii + .05, axis=1)
        distances = np.minimum(np.abs(distance - radii), np.abs(distance - radii - thicknesses))
        owners = np.argmin(distances, axis=1)
        surface = np.min(distances, axis=1)
        nearest = np.maximum(0., surface - diagonal)
        target = np.minimum(coarse, floor + .4 * nearest)
        scores = np.where(interior | (depth >= 12), 0., np.max(size) / target)
        for center, score, owner in zip(cell_centers, scores, owners):
            heapq.heappush(heaps[owner], (-float(score), next(serial), center, size, depth))

    seed_size = (upper - lower) / seed_shape
    axes = [lo + (np.arange(n) + .5) * width for lo, n, width in zip(lower, seed_shape, seed_size)]
    seeds = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
    # Bound temporary distance arrays for many-particle assemblies.
    for offset in range(0, len(seeds), 2048):
        insert(seeds[offset:offset + 2048], seed_size, 0)
    leaf_count = seed_count
    while leaf_count + 7 <= budget:
        # Equal-priority surface cells share refinement across particles instead
        # of consuming the budget in spatial insertion order along a polymer.
        owner = min((i for i, heap in enumerate(heaps) if heap),
                    key=lambda i: (round(heaps[i][0][0], 8), splits[i], i))
        if -heaps[owner][0][0] <= 1:
            break
        _, _, center, size, depth = heapq.heappop(heaps[owner])
        splits[owner] += 1
        insert(center + offsets * size / 4, size / 2, depth + 1)
        leaf_count += 7
    # Stable spatial ordering helps compression and repeatable exports.
    leaves = sorted(itertools.chain.from_iterable(heaps), key=lambda row: tuple(row[2]))
    points = np.array([row[2] for row in leaves])
    sizes = np.array([row[3] for row in leaves])
    refined = np.zeros(len(points), dtype=bool)
    if refine_gaps:
        # Refine whole cells intersecting the narrow neck between facing metal
        # surfaces. The extra samples cannot be displaced by the surface budget.
        diagonal = np.linalg.norm(sizes, axis=1) / 2
        interior = np.zeros(len(points), dtype=bool)
        for center, radius in zip(centers, radii):
            interior |= np.linalg.norm(points - center, axis=1) + diagonal <= radius + .05
        for i in range(len(centers)):
            for j in range(i + 1, len(centers)):
                separation = np.linalg.norm(centers[j] - centers[i])
                gap = separation - radii[i] - radii[j]
                if not 0 < gap <= 10:
                    continue
                axis = (centers[j] - centers[i]) / separation
                start = centers[i] + radii[i] * axis
                delta = points - start
                along = delta @ axis
                radial = np.linalg.norm(delta - along[:, None] * axis, axis=1)
                neck = np.sqrt(min(radii[i], radii[j]) * gap)
                refined |= ((along + diagonal >= 0) & (along - diagonal <= gap)
                            & (radial <= neck + diagonal) & ~interior)
    refined_count = int(refined.sum())
    if len(points) + 3 * refined_count > MAX_SAMPLES:
        raise ValueError('EM gap refinement exceeds the sample budget at this density; choose a lower quality. No sparse fallback was used.')
    if refined_count:
        # Four samples per original gap cell, bisecting its two longest axes.
        # Reserve this refinement beyond the surface budget so it is guaranteed.
        child_sizes = sizes[refined].copy()
        axes = np.argsort(-child_sizes, axis=1, kind='stable')[:, :2]
        shifts = []
        rows = np.arange(refined_count)
        for signs in itertools.product((-1, 1), repeat=2):
            shift = np.zeros_like(child_sizes)
            for dimension in range(2):
                axis = axes[:, dimension]
                shift[rows, axis] = signs[dimension] * sizes[refined][rows, axis] / 4
            shifts.append(shift)
        for dimension in range(2):
            child_sizes[rows, axes[:, dimension]] /= 2
        points = np.concatenate([points[~refined], *[points[refined] + shift for shift in shifts]])
        sizes = np.concatenate([sizes[~refined], *[child_sizes] * 4])
        order = np.lexsort(points.T[::-1])
        points, sizes = points[order], sizes[order]
    return points, sizes, {
        'layout': 'octree', 'criterion': 'distance to metal and dielectric-shell surfaces',
        'sample_count': len(points), 'sample_budget': min(MAX_SAMPLES, 4 * budget) if refine_gaps else budget,
        'base_sample_budget': budget, 'seed_sample_count': seed_count,
        'maximum_base_spacing_nm': spacing, 'minimum_density_per_nm3': 1 / spacing**3,
        'particle_count': len(centers), 'density_policy': 'physical-spacing-v1', 'gap_refined_cells': refined_count,
        'gap_sampling_multiplier': 4 if refine_gaps else 1, 'close_gap_threshold_nm': 10.,
        'requested_surface_spacing_nm': floor,
        'minimum_cell_width_nm': float(sizes.min()),
        'maximum_cell_width_nm': float(sizes.max()),
        'budget_limited': any(heap and -heap[0][0] > 1 for heap in heaps),
        'values': 'cell-center point samples, not cell averages',
    }
