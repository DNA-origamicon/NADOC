"""Far-field cross sections for one optical snapshot, without volume sampling."""
from importlib.metadata import version

import numpy as np

from backend.physics.em_analysis import (
    analysis_geometry, checked_shell, coupled_cluster, gap_warning, gold_permittivity, multipole_orders,
)


def wavelengths(start, stop, step):
    """Include both endpoints, shortening only the final interval if necessary."""
    values = start + step * np.arange(int((stop - start) / step) + 1)
    return np.append(values[values < stop - 1e-10], stop)


def converged_sections(solve_order, orders, wavelength):
    previous = None
    for order in orders:
        cluster = solve_order(order)
        sections = cluster.cross_sections()
        values = np.array([sections.extinction, sections.absorption, sections.scattering], dtype=float)
        if not np.all(np.isfinite(values)) or np.any(values < 0) or values[0] <= 0:
            raise ValueError(f'Nonphysical cross sections at {wavelength:g} nm, order {order}.')
        if not np.isclose(values[0], values[1] + values[2], rtol=1e-7, atol=0):
            raise ValueError(f'Energy balance failed at {wavelength:g} nm.')
        if previous is not None:
            error = np.max(np.abs(values - previous) / np.maximum(values, values[0] * 1e-12))
            if error < .01:
                return dict(wavelength_nm=float(wavelength), extinction_nm2=float(values[0]),
                            absorption_nm2=float(values[1]), scattering_nm2=float(values[2]),
                            multipole_order=order, relative_change=float(error),
                            linear_residual=getattr(cluster, 'linear_solve', {}).get('residual'),
                            backward_error=getattr(cluster, 'linear_solve', {}).get('backward_error'))
        previous = values
    raise ValueError(f'Cross sections did not converge to 1% at {wavelength:g} nm through order {order}.')


def fit_peak(samples):
    """Local quadratic estimate of the strongest resolved extinction maximum."""
    values = np.array([s['extinction_nm2'] for s in samples])
    if len(values) < 5:
        return None
    i = int(np.argmax(values))
    if i < 2 or i + 2 >= len(values):
        return None
    y = values[i-2:i+3]
    if not (y[0] < y[1] <= y[2] >= y[3] > y[4]) or y[1] == y[2] == y[3]:
        return None
    x = np.array([s['wavelength_nm'] for s in samples[i-2:i+3]])
    # Center the coordinates before least squares to avoid cancellation.
    a, b, c = np.polyfit(x - x[2], y, 2)
    if a >= 0:
        return None
    offset = -b / (2*a)
    center = x[2] + offset
    if not x[1] <= center <= x[3]:
        return None
    height = c + b*offset/2
    predicted = height + a*(x-center)**2
    r2 = 1 - np.sum((predicted-y)**2) / np.sum((y-y.mean())**2)
    if not np.isfinite(r2) or r2 < .9 or np.any(predicted < 0):
        return None
    return dict(center_nm=float(center), height_nm2=float(height), curvature=float(a),
                start_nm=float(x[0]), stop_nm=float(x[-1]), r_squared=float(r2))


def spectrum(payload, *, basis_override=None):
    if payload.get('isolated_only'):
        # All particles share the same shell and medium. A sphere in isolation
        # is translation invariant, so identical diameters need only one solve.
        from collections import Counter
        counts = Counter(p['diameter_nm'] for p in payload['particles'])
        groups = []
        for diameter, count in sorted(counts.items()):
            sphere = dict(id='isolated', diameter_nm=diameter, center_nm=[0, 0, 0])
            result = spectrum({**payload, 'particles': [sphere], 'isolated_only': False})
            groups.append(dict(diameter_nm=diameter, count=count, samples=result['samples'],
                               peak_fit=result['peak_fit']))
        return dict(isolated=groups)

    import miepy
    particles = payload['particles']
    world, radii, origin, basis, centers, _, _, gaps = analysis_geometry(particles)
    if basis_override is not None:
        basis = basis_override
        centers = (world - origin) @ basis.T
    shell, thicknesses = checked_shell(particles, payload, centers, radii)
    parallel = payload['polarization'] == 'parallel'
    source = miepy.sources.plane_wave([1, 0] if parallel else [0, 1])
    solver_version = version('miepy')

    def sample(wavelength):
        eps = gold_permittivity(wavelength)

        def solve_order(order):
            return coupled_cluster(centers, radii, source, wavelength, eps, order, shell,
                                   thicknesses, solver_version)

        return converged_sections(solve_order, multipole_orders(gaps), wavelength)

    grid = wavelengths(payload['start_nm'], payload['stop_nm'], payload['step_nm'])
    samples = [sample(w) for w in grid]
    return dict(samples=samples, peak_fit=fit_peak(samples), gap_warning=gap_warning(gaps),
                gap_nm=min(gaps) if gaps else None, dna_shell=shell, medium_index=1.333,
                polarization_world=basis[0 if parallel else 1].tolist(), propagation_world=basis[2].tolist(),
                solver=f'MiePy {solver_version} classical multipoles', inputs=payload)
