"""Experimental electric point-dipole response; no molecular authoring.

exp(-i omega t), vacuum wavelength in nm, lossless nonmagnetic host n.
alpha = alpha_SI / (4*pi*epsilon_0*n**2), in nm^3;
q = p / (4*pi*epsilon_0*n**2), in nm^3 times the input field unit.
The homogeneous radiation self term is included exactly once, in alpha.
"""
from __future__ import annotations

import numpy as np

MAX_SITES = 256  # Dense reference solver, deliberately bounded before allocation.


def finite_array(value, shape, name, *, complex_=False):
    array = np.asarray(value, dtype=complex if complex_ else float)
    if array.shape != shape or not np.all(np.isfinite(array)):
        raise ValueError(f'{name} must be finite with shape {shape}.')
    return array


def wavenumber(wavelength_nm, host_index):
    if not np.isfinite(wavelength_nm) or wavelength_nm <= 0:
        raise ValueError('Vacuum wavelength must be finite and positive.')
    if not np.isfinite(host_index) or host_index <= 0:
        raise ValueError('A real positive lossless host index is required.')
    return 2 * np.pi * host_index / wavelength_nm


def validate_bare_tensors(tensors):
    """Reciprocal passive *bare* electric tensors, before radiation dressing."""
    value = np.asarray(tensors, dtype=complex)
    if value.ndim != 3 or value.shape[1:] != (3, 3) or not np.all(np.isfinite(value)):
        raise ValueError('Polarizabilities must be finite (N, 3, 3) tensors.')
    for tensor in value:
        scale = max(float(np.linalg.norm(tensor)), 1e-30)
        if np.linalg.norm(tensor - tensor.T) > 1e-10 * scale:
            raise ValueError('Reciprocal tensors must be symmetric (not Hermitian).')
        loss = (tensor - tensor.conj().T) / (2j)
        if np.linalg.eigvalsh(loss).min() < -1e-10 * scale:
            raise ValueError('Bare tensor has active/nonpassive eigenresponse.')
    return value


def radiation_dress(bare, k):
    """alpha = (I - i*2*k^3*alpha_bare/3)^-1 alpha_bare.

    This formulation permits zero/singular bare polarizabilities.
    """
    bare = validate_bare_tensors(bare)
    return np.linalg.solve(np.eye(3) - 2j * k**3 / 3 * bare, bare)


def electric_green(displacements_nm, k):
    """Retarded host field per q; (..., 3) displacements, no self term."""
    r = np.asarray(displacements_nm, dtype=float)
    if r.ndim < 1 or r.shape[-1] != 3 or not np.all(np.isfinite(r)):
        raise ValueError('Displacements must be finite (..., 3) vectors.')
    distance = np.linalg.norm(r, axis=-1)
    if np.any(distance == 0):
        raise ValueError('Coincident dipoles: the homogeneous Green tensor is singular.')
    direction = r / distance[..., None]
    nn = direction[..., :, None] * direction[..., None, :]
    identity = np.eye(3)
    near = (1 / distance**3 - 1j * k / distance**2)[..., None, None]
    far = (k**2 / distance)[..., None, None]
    return np.exp(1j * k * distance)[..., None, None] * (
        near * (3 * nn - identity) + far * (identity - nn))


def solve_dipoles(positions_nm, bare_alpha_nm3, driving_field, wavelength_nm,
                  host_index=1.0, *, scattered_green=None):
    """Solve q_i = alpha_i (E_bg,i + sum_j G_ij q_j).

    E_bg includes illumination and any metal response *without* these dipoles.
    Optional scattered_green[i,j,a,b] is the environment-scattered field at i
    per q_j, INCLUDING finite i=j reaction terms. It must exclude the direct
    homogeneous Green tensor and its radiation self term. Supplying this array
    does not qualify an environment adapter; caller owns its physics/convergence.
    """
    count = len(positions_nm)
    if not 1 <= count <= MAX_SITES:
        raise ValueError(f'Reference solve requires 1–{MAX_SITES} sites.')
    positions = finite_array(positions_nm, (count, 3), 'positions')
    bare = finite_array(bare_alpha_nm3, (count, 3, 3), 'alpha', complex_=True)
    driving = finite_array(driving_field, (count, 3), 'driving field', complex_=True)
    k = wavenumber(wavelength_nm, host_index)
    alpha = radiation_dress(bare, k)
    green = np.zeros((count, count, 3, 3), dtype=complex)
    offdiag = ~np.eye(count, dtype=bool)
    displacements = positions[:, None, :] - positions[None, :, :]
    green[offdiag] = electric_green(displacements[offdiag], k)
    if scattered_green is not None:
        scattered = finite_array(scattered_green, green.shape, 'scattered Green tensor', complex_=True)
        if not np.allclose(scattered, scattered.transpose(1, 0, 3, 2), rtol=1e-9, atol=1e-13):
            raise ValueError('Environment Green tensor must obey reciprocity.')
        green += scattered
    blocks = -np.einsum('iab,ijbc->ijac', alpha, green)
    blocks[np.arange(count), np.arange(count)] += np.eye(3)
    matrix = blocks.transpose(0, 2, 1, 3).reshape(3 * count, 3 * count)
    rhs = np.einsum('iab,ib->ia', alpha, driving).reshape(-1)
    condition = float(np.linalg.cond(matrix))
    if not np.isfinite(condition) or condition > 1e12:
        raise ValueError('Ill-conditioned dipole response; inspect parameters and site separations.')
    q = np.linalg.solve(matrix, rhs).reshape(count, 3)
    local = driving + np.einsum('ijab,jb->ia', green, q)
    residual = float(np.linalg.norm(matrix @ q.ravel() - rhs) / max(np.linalg.norm(rhs), 1e-30))
    if not np.all(np.isfinite(q)) or not np.isfinite(residual) or residual > 1e-9:
        raise ValueError('Dipole solve failed its residual check.')
    return {'dipoles': q, 'local_field': local, 'dressed_alpha_nm3': alpha,
            'relative_residual': residual, 'condition_number': condition,
            'environment': 'supplied_scattered_green' if scattered_green is not None else 'homogeneous'}
