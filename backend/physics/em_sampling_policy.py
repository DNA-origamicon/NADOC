"""Physical sampling density shared by single-part and assembly EM volumes."""
import numpy as np

# Preserve the existing archive envelope; never silently coarsen a requested grid.
MAX_SAMPLES = 5 * 49**3
MAX_SPACING_NM = {25: 4., 33: 2., 49: 1.}


def density_shape(lower, upper, resolution, *, vertices=False):
    spacing = MAX_SPACING_NM[resolution]
    extent = np.asarray(upper) - lower
    step = min(spacing, float(np.max(extent)) / (resolution - 1)) if vertices else spacing
    shape = np.maximum(1, np.ceil(extent / step).astype(int))
    if vertices:
        shape = shape + 1
    if int(np.prod(shape)) > MAX_SAMPLES:
        raise ValueError('Requested EM sampling density exceeds the sample budget; choose a lower quality or a smaller field volume. No sparse fallback was used.')
    return shape, spacing


def refinement_budget(resolution, count, seed_count):
    return max(seed_count, min(MAX_SAMPLES // 4, resolution**3 * max(1, count)))
