"""Resource admission for the bounded full-wave assembly workflow."""
import numpy as np

MAX_PARTICLES = 1024
MAX_SOLVE_BYTES = 4 * 1024**3


def admit_multipole_order(count, order):
    # Two polarizations, sum(2*l+1) for l=1..order. Reserve six complex
    # matrices for interaction construction, coated re-solves and solver copies.
    coefficients = count * 2 * order * (order + 2)
    estimated = 6 * 16 * coefficients**2
    if estimated > MAX_SOLVE_BYTES:
        raise ValueError(
            f'{count} spheres at multipole order {order} exceed the 4 GiB '
            'interaction-matrix budget before convergence. No field map was published.')
    return estimated


def exterior_mask(points, centers, radii, margin=.05):
    """Avoid allocating a samples × particles × 3 volume for large assemblies."""
    points = np.asarray(points)
    result = np.ones(len(points), dtype=bool)
    for center, radius in zip(centers, radii):
        result &= np.linalg.norm(points - center, axis=1) > radius + margin
    return result
