"""Read-only molecular optical parameter mapping and JSON research CLI.

No built-in DNA parameters: each site selects a supplied, provenance-bearing
tensor record. Frames/optical centers must be explicitly supplied by the caller.
"""
from __future__ import annotations

import hashlib
import json
import sys

import numpy as np

from backend.physics.em_dipoles import (
    MAX_SITES, finite_array, solve_dipoles, validate_bare_tensors, wavenumber,
)


FRAME_CONVENTION = 'columns: a1, a3_cross_a1, a3'


def orientation_frame(a1, a3):
    """Read existing oxDNA axes; reject invalid axes rather than repair geometry."""
    x = finite_array(a1, (3,), 'a1')
    z = finite_array(a3, (3,), 'a3')
    rotation = np.column_stack((x, np.cross(z, x), z))
    return validate_frame(rotation)


def validate_frame(value):
    rotation = finite_array(value, (3, 3), 'local-to-world frame')
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-6, rtol=0) or not np.isclose(
        np.linalg.det(rotation), 1, atol=1e-6, rtol=0
    ):
        raise ValueError('A proper orthonormal local-to-world frame is required.')
    return rotation


def tensor_at(record, wavelength_nm, host_index):
    """Linear interpolation in photon frequency, no extrapolation.

    This is tabulated interpolation, not a causal oscillator fit. Host-normalized
    input must already embody the chosen solvent/local-field convention.
    """
    wavenumber(wavelength_nm, host_index)
    required = ('chemical_fragment', 'charge', 'method', 'environment', 'source',
                'broadening', 'optical_center', 'frame_definition', 'validation_status')
    provenance = record.get('provenance', {})
    if any(key not in provenance or provenance[key] is None or provenance[key] == '' for key in required):
        raise ValueError('Tensor provenance is incomplete.')
    if record.get('units') != 'host_normalized_nm3' or record.get('response') != 'bare':
        raise ValueError('Require bare host_normalized_nm3 tensors; no implicit unit or radiation conversion.')
    if record.get('time_convention') != 'exp(-i omega t)' or record.get('frame_convention') != FRAME_CONVENTION:
        raise ValueError('Unsupported time or local-frame convention.')
    if record.get('host_index') != host_index:
        raise ValueError('Tensor and solver host indices differ; solvent conversion is not automatic.')
    wavelengths = np.asarray(record['wavelength_nm'], dtype=float)
    if wavelengths.ndim != 1 or not len(wavelengths) or not np.all(np.isfinite(wavelengths)) or np.any(
        wavelengths <= 0
    ) or np.any(np.diff(wavelengths) <= 0):
        raise ValueError('Tensor wavelengths must be positive, finite and strictly increasing.')
    shape = (len(wavelengths), 3, 3)
    alpha = finite_array(record['real'], shape, 'tensor real') + 1j * finite_array(record['imag'], shape, 'tensor imag')
    validate_bare_tensors(alpha)
    if not wavelengths[0] <= wavelength_nm <= wavelengths[-1]:
        raise ValueError('Requested wavelength is outside the parameter range.')
    frequency = 1 / wavelengths[::-1]
    flat = alpha[::-1].reshape(-1, 9)
    result = np.array([np.interp(1 / wavelength_nm, frequency, flat[:, j]) for j in range(9)])
    return result.reshape(3, 3)


def analyze(payload):
    """Bounded homogeneous-host plane-wave solve. Gold coupling is not exposed here."""
    allowed = {'schema', 'source', 'wavelength_nm', 'host_index', 'parameters', 'sites', 'illumination'}
    if set(payload) - allowed or payload.get('schema') != 'nadoc-molecular-optics-v1':
        raise ValueError('Unsupported molecular optics schema/fields (gold and shells are not supported).')
    if not isinstance(payload.get('source'), str) or not payload['source'].strip():
        raise ValueError('An input source/frame reference is required.')
    wavelength, host = payload['wavelength_nm'], payload['host_index']
    k = wavenumber(wavelength, host)
    sites = payload['sites']
    if not 1 <= len(sites) <= MAX_SITES:
        raise ValueError(f'Reference analysis requires 1–{MAX_SITES} sites.')
    ids = [site['id'] for site in sites]
    if any(not isinstance(identifier, str) or not identifier for identifier in ids) or len(set(ids)) != len(ids):
        raise ValueError('Sites require unique nonempty string IDs.')
    positions, tensors = [], []
    for site in sites:
        if set(site) != {'id', 'parameter', 'position_nm', 'frame'}:
            raise ValueError('Each site requires exactly id, parameter, position_nm and frame.')
        positions.append(finite_array(site['position_nm'], (3,), 'optical center'))
        rotation = validate_frame(site['frame'])
        local = tensor_at(payload['parameters'][site['parameter']], wavelength, host)
        tensors.append(rotation @ local @ rotation.T)
    positions = np.array(positions)
    illumination = payload['illumination']
    if set(illumination) != {'direction', 'real', 'imag'}:
        raise ValueError('Illumination requires direction, real and imag vectors.')
    direction = finite_array(illumination['direction'], (3,), 'propagation direction')
    amplitude = finite_array(illumination['real'], (3,), 'E real') + 1j * finite_array(illumination['imag'], (3,), 'E imag')
    norm = np.linalg.norm(amplitude)
    if not np.isclose(np.linalg.norm(direction), 1, atol=1e-8, rtol=0) or norm == 0 or abs(direction @ amplitude) > 1e-10 * norm:
        raise ValueError('Require unit propagation and nonzero transverse electric amplitude.')
    driving = np.exp(1j * k * (positions @ direction))[:, None] * amplitude
    result = solve_dipoles(positions, tensors, driving, wavelength, host)
    encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    output = {'schema': 'nadoc-molecular-optics-result-v1', 'input': payload,
              'input_sha256': hashlib.sha256(encoded).hexdigest(), 'site_ids': ids,
              'model': 'experimental homogeneous electric point dipoles; no gold coupling',
              'dipole_units': 'p/(4*pi*epsilon_0*host_index^2), nm^3 times input field unit',
              'relative_residual': result['relative_residual'], 'condition_number': result['condition_number']}
    for key in ('dipoles', 'local_field', 'dressed_alpha_nm3'):
        output[key] = {'real': result[key].real.tolist(), 'imag': result[key].imag.tolist()}
    return output


def main():
    try:
        result = analyze(json.load(sys.stdin))
        json.dump(result, sys.stdout, allow_nan=False)
        sys.stdout.write('\n')
    except (ValueError, KeyError, TypeError, np.linalg.LinAlgError) as exc:
        print(f'MOLECULAR_OPTICS_INPUT_OR_SOLVE_ERROR: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
