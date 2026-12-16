"""Read-only, full-wave gold sphere analysis. Executed in the isolated EM environment.

Coordinates and wavelength use nm throughout. MiePy uses exp(-i omega t), hence
passive gold has positive Im(epsilon). No molecular structure is authored here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time

import numpy as np

from backend.physics.em_limits import MAX_PARTICLES, admit_multipole_order, exterior_mask

GOLD_TABLE = Path(__file__).resolve().parents[1] / 'data/photophysics/gold_johnson_christy.yml'


def gold_permittivity(wavelength_nm=520.0):
    rows = []
    for line in GOLD_TABLE.read_text().splitlines():
        fields = line.split()
        if len(fields) == 3:
            try:
                rows.append([float(value) for value in fields])
            except ValueError:
                pass
    table = np.array(rows)
    wavelength_um = wavelength_nm / 1000
    if not table[0, 0] <= wavelength_um <= table[-1, 0]:
        raise ValueError('Wavelength is outside the gold optical-constant table.')
    n = np.interp(wavelength_um, table[:, 0], table[:, 1])
    k = np.interp(wavelength_um, table[:, 0], table[:, 2])
    return complex(n, k) ** 2


def analysis_geometry(particles):
    centers = np.array([p['center_nm'] for p in particles], dtype=float)
    radii = np.array([p['diameter_nm'] / 2 for p in particles], dtype=float)
    if not (1 <= len(particles) <= MAX_PARTICLES) or centers.shape != (len(particles), 3):
        raise ValueError(f'Select a scene containing 1–{MAX_PARTICLES} gold spheres.')
    if not np.all(np.isfinite(centers)) or not np.all(np.isfinite(radii)) or np.any((radii < 2.5) | (radii > 50)):
        raise ValueError('Finite coordinates and gold diameters from 5 to 100 nm are required.')
    gaps = [float(np.linalg.norm(centers[j] - centers[i]) - radii[i] - radii[j])
            for i in range(len(centers)) for j in range(i + 1, len(centers))]
    if gaps and min(gaps) <= 0:
        raise ValueError(f'Metal spheres touch or overlap (minimum gap {min(gaps):.4g} nm). Classical EM requires positive gaps. Conductive contact is unsupported.')
    origin = centers.mean(axis=0)
    axis = centers[1] - centers[0] if len(centers) > 1 else np.array([1., 0., 0.])
    axis /= np.linalg.norm(axis)
    helper = np.eye(3)[np.argmin(np.abs(axis))]
    transverse = np.cross(helper, axis)
    transverse /= np.linalg.norm(transverse)
    basis = np.array([axis, transverse, np.cross(axis, transverse)])
    local = (centers - origin) @ basis.T
    lower = np.min(local - radii[:, None], axis=0) - 10
    upper = np.max(local + radii[:, None], axis=0) + 10
    if np.max(upper - lower) > 100000:
        raise ValueError('The experimental field volume is limited to 100000 nm per axis.')
    return centers, radii, origin, basis, local, lower, upper, gaps


def gap_warning(gaps):
    if gaps and min(gaps) < 2:
        regime = 'Sub-nanometer gap' if min(gaps) < 1 else 'Small gap'
        return (f'{regime} ({min(gaps):.3g} nm). Classical estimate only. '
                'Nonlocal screening, tunneling and charge transfer are excluded.')
    return ''


def multipole_orders(gaps, compute='cpu'):
    # Orders above the native sampling kernels use the CPU reference evaluator.
    return range(4, 31, 2)


def checked_shell(particles, payload, centers, radii):
    from backend.physics.em_shell import shell_parameters
    shell = shell_parameters(particles, payload.get('shell') or {})
    thicknesses = np.array(shell['thickness_by_particle_nm'])
    coated = np.any(thicknesses > 0)
    if coated:
        for i in range(len(centers)):
            for j in range(i + 1, len(centers)):
                separation = np.linalg.norm(centers[j] - centers[i])
                if separation <= radii[i] + radii[j] + thicknesses[i] + thicknesses[j]:
                    raise ValueError(
                        'DNA dielectric shells overlap or touch. '
                        f'This pair has a {separation - radii[i] - radii[j]:.2f} nm metal gap, '
                        f'but its shells require {thicknesses[i] + thicknesses[j]:.2f} nm '
                        f'({thicknesses[i]:.2f} + {thicknesses[j]:.2f} nm). '
                        'Concentric-shell multipoles require separated shells. '
                        'Choose a measured smaller thickness or calculate without DNA coating; '
                        'compressed/interpenetrating DNA needs a spatial dielectric solver.')
    return shell, thicknesses


def coupled_cluster(centers, radii, source, wavelength, eps, order, shell, thicknesses,
                    solver_version, progress=lambda **kw: None):
    import miepy
    from backend.physics.em_shell import apply_shell
    blocked = len(radii) > 64
    if not blocked:
        try:
            admit_multipole_order(len(radii), order)
        except ValueError:
            blocked = True
    if blocked and solver_version != '1.1.0':
        raise ValueError('Bounded coupled assembly solves require the qualified MiePy 1.1.0 engine.')
    cluster = miepy.sphere_cluster(position=centers, radius=radii,
        material=miepy.constant_material(eps=eps), source=source, wavelength=wavelength,
        lmax=order, medium=miepy.constant_material(index=1.333), interactions=False)
    if np.any(thicknesses > 0):
        apply_shell(cluster, thicknesses, shell['refractive_index'])
    cluster.optical_thickness = thicknesses
    if len(radii) == 1:
        cluster.linear_solve = {'method': 'single sphere', 'residual': 0., 'backward_error': 0.}
    elif blocked:
        from backend.physics.em_block_solve import solve_blocked
        solve_blocked(cluster, progress)
    else:
        from backend.physics.em_balance import solve_dense
        solve_dense(cluster)
    return cluster


def solve(payload, *, reference=False, arrays=False, tile_sink=None, progress=lambda **kw: None, tile_workers=1, tile_transform=None):
    import miepy
    from importlib.metadata import version

    started = time.monotonic()
    solver_version = version('miepy')
    # Only the pinned convention has been qualified against the independent
    # evaluator. Other installed versions retain their own field implementation.
    engine = payload.get('solver', 'multipole')
    if engine not in ('multipole', 'multipole_reference'):
        raise ValueError('Unknown EM solver.')
    optimized = not reference and engine == 'multipole' and solver_version == '1.1.0'
    if optimized:
        from backend.physics.em_field_evaluator import exterior_electric_field
        evaluate_field = exterior_electric_field
    else:
        evaluate_field = lambda cluster, points: cluster.E_field(*points.T, interior=False)
    compute = payload.get('compute_backend', 'cpu')
    if compute not in ('cpu', 'gpu'):
        raise ValueError('Unknown EM compute backend.')
    device = None
    if compute == 'gpu':
        if not optimized:
            raise ValueError('GPU sampling requires the qualified MiePy 1.1.0 multipole solver.')
        from backend.physics.em_gpu import exterior_electric_field, device_info
        evaluate_field = exterior_electric_field
        device = device_info()
    particles = payload['particles']
    _, radii, origin, basis, centers, lower, upper, gaps = analysis_geometry(particles)
    from backend.physics.em_shell import coated_field
    shell, thicknesses = checked_shell(particles, payload, centers, radii)
    coated = np.any(thicknesses > 0)
    if coated:
        outer = radii + thicknesses
        lower = np.min(centers - outer[:, None], axis=0) - 10
        upper = np.max(centers + outer[:, None], axis=0) + 10
        if np.max(upper - lower) > 100000:
            raise ValueError('Coated field volume exceeds 100000 nm per axis.')
        exterior = evaluate_field
        evaluate_field = lambda cluster, points: coated_field(cluster, points, thicknesses, shell['refractive_index'], exterior)
    resolution = payload.get('resolution', 33)
    if resolution not in (25, 33, 49):
        raise ValueError('Grid resolution must be 25, 33 or 49.')
    polarization = payload.get('polarization', 'parallel')
    if polarization not in ('parallel', 'perpendicular'):
        raise ValueError('Unknown polarization.')
    wavelength = float(payload.get('wavelength_nm', 520))
    eps = gold_permittivity(wavelength)
    sampling = payload.get('sampling', 'uniform')
    if sampling not in ('uniform', 'adaptive', 'field_adaptive'):
        raise ValueError('Unknown sampling grid.')
    progress(stage="Preparing sampling grid")
    spatial = {}
    tiled = tile_sink is not None
    if tiled:
        from backend.physics.em_tiles import field_tiles
        tiles = list(field_tiles(lower, upper, resolution))
        # Convergence probes are independent of the potentially massive volume.
        axes = [np.linspace(lo, hi, 6) for lo, hi in zip(lower, upper)]
        points = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
        sampling_info = {}
        shape = [0]
    elif sampling in ('adaptive', 'field_adaptive'):
        from backend.physics.em_sampling import adaptive_grid
        points, sizes, sampling_info = adaptive_grid(centers, radii, thicknesses, lower, upper, resolution)
        spatial = {'sample_positions_nm': points if arrays else points.tolist(),
                   'cell_sizes_nm': sizes if arrays else sizes.tolist()}
        shape = [len(points)]
    else:
        from backend.physics.em_sampling_policy import density_shape
        counts, spacing = density_shape(lower, upper, resolution, vertices=True)
        axes = [np.linspace(lo, hi, n) for lo, hi, n in zip(lower, upper, counts)]
        points = np.stack(np.meshgrid(*axes, indexing='ij'), axis=-1).reshape(-1, 3)
        shape = counts.tolist()
        sampling_info = {'layout': 'uniform', 'sample_count': len(points),
                         'maximum_base_spacing_nm': spacing, 'minimum_density_per_nm3': 1 / spacing**3,
                         'density_policy': 'physical-spacing-v1', 'particle_count': len(centers)}
    outside = exterior_mask(points, centers, radii)
    probes = points[outside][::max(1, int(outside.sum()) // 160)]
    # Add gap-axis probes so a sparse volume sample cannot miss the interparticle gap.
    probe_batches = [probes]
    nearest_pairs = set()
    if tiled and len(centers) > 1:
        from scipy.spatial import cKDTree
        neighbors = cKDTree(centers).query(centers, k=min(5, len(centers)))[1]
        nearest_pairs = {tuple(sorted((i, int(j)))) for i, row in enumerate(neighbors) for j in row if i != j}
    if tiled:
        directions = np.r_[np.eye(3), -np.eye(3)]
        for center, radius, thickness in zip(centers, radii, thicknesses):
            probe_batches.append(center + directions * (radius + .1))
            if thickness:
                probe_batches.append(center + directions * (radius + thickness + .1))
    for i in range(len(centers)):
        for j in range(i + 1, len(centers)):
            direction = centers[j] - centers[i]
            if tiled and (i, j) not in nearest_pairs and np.linalg.norm(direction) - radii[i] - radii[j] > 10:
                continue
            direction /= np.linalg.norm(direction)
            offset = min(.1, (np.linalg.norm(centers[j] - centers[i]) - radii[i] - radii[j]) / 4)
            a, b = centers[i] + direction * (radii[i] + offset), centers[j] - direction * (radii[j] + offset)
            probe_batches.append(np.linspace(a, b, 25))
    probes = np.concatenate(probe_batches)
    # The display mask still excludes 0.05 nm. Convergence must also
    # cover the interior of narrow gaps even when the display masks them.
    probes = probes[exterior_mask(probes, centers, radii, margin=min(.05, min(gaps, default=2) / 8))]
    # Probe convergence stays on the qualified CPU path; tiny GPU launches would
    # add overhead and should not change the selected truncation order.
    probe_field = evaluate_field
    if optimized:
        from backend.physics.em_field_evaluator import exterior_electric_field_reference as cpu_field
        probe_field = (lambda cluster, points: coated_field(cluster, points, thicknesses,
                       shell['refractive_index'], cpu_field)) if coated else cpu_field
    source = miepy.sources.plane_wave([1, 0] if polarization == 'parallel' else [0, 1])
    previous = None
    error = None
    preparation_seconds = time.monotonic() - started
    convergence_started = time.monotonic()
    for order in multipole_orders(gaps, compute):
        progress(stage=f'Multipole convergence · order {order}')
        cluster = coupled_cluster(centers, radii, source, wavelength, eps, order, shell,
                                  thicknesses, solver_version, progress)
        fields = probe_field(cluster, probes)
        if previous is not None:
            error = float(np.max(np.linalg.norm(fields - previous, axis=0) / np.maximum(np.linalg.norm(fields, axis=0), 1.)))
            if error < .01:
                break
        previous = fields
    if error is None or not np.isfinite(error) or error >= .01:
        raise ValueError('Multipole probe convergence did not reach 1%. No field map was published; this geometry needs a higher-order solver.')
    convergence_seconds = time.monotonic() - convergence_started
    if order > 12 and compute == 'gpu':
        evaluate_field = probe_field
        compute, device = 'cpu', None
    field_started = time.monotonic()
    def sample(sample_points, *, label=""):

        mask = exterior_mask(sample_points, centers, radii)
        intensity = np.zeros(len(sample_points))
        indices = np.flatnonzero(mask)
        batch = 65536 if compute == 'gpu' else 2048
        for offset in range(0, len(indices), batch):
            if tiled:
                progress(stage=f'{label} · field batches · {len(indices):,} exterior samples', completed=offset, total=len(indices))
            selected = indices[offset:offset + batch]
            fields = evaluate_field(cluster, sample_points[selected])
            intensity[selected] = np.sum(np.abs(fields) ** 2, axis=0)
        return intensity, mask

    from backend.physics.em_native import runtime as native_runtime
    native_cpu = optimized and order <= 12 and compute == 'cpu' and native_runtime() is not None
    evaluator_name = ('nadoc-cuda-exterior-vsh-v1' if compute == 'gpu' else
                      'nadoc-native-exterior-vsh-v1' if native_cpu else
                      'nadoc-exterior-vsh-v1' if optimized else 'miepy-reference')
    if tiled:
        from backend.physics.em_tile_output import evaluate_tiles
        return evaluate_tiles(tiles, sample, centers, radii, thicknesses, resolution, sampling,
            tile_sink, progress, workers=tile_workers if native_cpu else 1, transform=tile_transform, payload=payload, origin=origin, basis=basis, lower=lower, upper=upper,
            shell=shell, gaps=gaps, order=order, error=error, started=started,
            solver_version=solver_version, metadata={'gap_warning': gap_warning(gaps), 'linear_solve': cluster.linear_solve,
                'probe_count': len(probes),
                'field_evaluator': evaluator_name,
                'timing_seconds': {'preparation': preparation_seconds, 'convergence': convergence_seconds}})
    values, outside = sample(points)
    if sampling == 'field_adaptive':
        from backend.physics.em_field_sampling import refine_field
        points, sizes, values, outside, refinement = refine_field(
            points, sizes, values, outside, sample, resolution, centers=centers)
        sampling_info.update(refinement)
        spatial = {'sample_positions_nm': points if arrays else points.tolist(),
                   'cell_sizes_nm': sizes if arrays else sizes.tolist()}
        shape = [len(points)]
    if not np.all(np.isfinite(values)):
        raise ValueError('Non-finite electric field encountered. No field map was published.')
    peak = int(np.argmax(values))
    field_seconds = time.monotonic() - field_started
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
    return {
        'quantity': '|E_total|²/|E_incident|²', 'wavelength_nm': wavelength, 'medium_index': 1.333,
        'solver': f'MiePy {solver_version} generalized multiparticle Mie',
        'field_evaluator': evaluator_name,
        'compute_backend': compute, 'compute_device': device,
        'timing_seconds': {'preparation': preparation_seconds, 'convergence': convergence_seconds,
                           'field_grid': field_seconds},
        'source_sha256': hashlib.sha256(canonical.encode()).hexdigest(),
        'inputs': payload, 'dna_shell': shell, 'solver_option': engine, 'gold_epsilon': [eps.real, eps.imag],
        'gold_table_sha256': hashlib.sha256(GOLD_TABLE.read_bytes()).hexdigest(),
        'origin_nm': origin.tolist(), 'basis': basis.tolist(), 'lower_nm': lower.tolist(),
        'upper_nm': upper.tolist(), 'shape': shape, 'sampling': sampling_info, **spatial,
        # Archives retain the unrounded float64 field without allocating Python
        # scalars. The existing interactive JSON contract remains unchanged.
        'intensity': values if arrays else np.round(values, 6).tolist(),
        'outside': outside if arrays else outside.tolist(),
        'linear_solve': cluster.linear_solve, 'gap_warning': gap_warning(gaps), 'gap_nm': min(gaps) if gaps else None, 'multipole_order': order,
        'probe_relative_error': error, 'probe_count': len(probes),
        'peak_intensity': float(values[peak]), 'peak_position_nm': (origin + points[peak] @ basis).tolist(),
        'polarization_world': basis[0 if polarization == 'parallel' else 1].tolist(),
        'propagation_world': basis[2].tolist(), 'elapsed_seconds': time.monotonic() - started,
        'assumptions': ['Water background; spherical gold with bulk Johnson–Christy optical constants.',
            ('Full-coverage concentric effective DNA dielectric shells; origami body and substrate excluded.' if coated else 'DNA, ligands, coatings and substrates excluded from the optical medium.'),
            'Static snapshot; no thermal ensemble, heating, tunnelling or fluorescence-yield calculation.',
            'Metal interiors and a 0.05 nm surface margin are masked, not zero field.',
            '1% convergence is checked at probes, not a full grid-refinement certificate. Peak is a sampled grid maximum.'],
    }


if __name__ == '__main__':
    import contextlib
    import sys
    def output(request):
        with contextlib.redirect_stdout(sys.stderr):
            if request.get('analysis') == 'strain':
                from backend.physics.em_strain import strain_sweep
                path = Path(request['progress_path'])
                def report(done, total, frame, mode):
                    temporary = path.with_suffix('.tmp')
                    temporary.write_text(json.dumps(dict(done=done, total=total, frame=frame, mode=mode)))
                    temporary.replace(path)
                result = strain_sweep(request, report)
            elif request.get('analysis') == 'spectrum':
                from backend.physics.em_spectrum import spectrum
                result = spectrum(request)
            else:
                result = solve(request)
        print(json.dumps(result, allow_nan=False, separators=(',', ':')), flush=True)

    try:
        if sys.argv[1:] == ['--stream']:
            # One bounded volume at a time; imports are reused across frames.
            # Fail closed on the first invalid/nonconvergent frame, never reuse
            # stale fields or interpolate missing frames into scientific output.
            for line in sys.stdin:
                output(json.loads(line))
        elif not sys.argv[1:]:
            output(json.load(sys.stdin))
        else:
            raise ValueError('Usage: python -m backend.physics.em_analysis [--stream]')
    except Exception as exc:
        print(json.dumps({'error': str(exc)}), flush=True)
        sys.exit(1)
