"""Convert real TDDFT transition dipoles into a vacuum bare tensor table.

This imports computed transitions; it does not run quantum chemistry, select a
functional, build molecules, or infer a solvent/local-field correction.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from backend.physics.em_dipoles import finite_array
from backend.physics.em_molecular import FRAME_CONVENTION, tensor_at

HARTREE_EV = 27.211386245981
HC_EV_NM = 1239.8419843320026
BOHR_NM = 0.0529177210544


def transition_table(payload):
    """Length-gauge electric dipoles, real wavefunctions, ground-state response.

    alpha_ab(w) = sum_s d_sa d_sb [1/(E_s-w-i gamma_s)
                                      +1/(E_s+w+i gamma_s)] in atomic units.
    Retains resonant AND antiresonant poles. gamma is the Lorentzian half width.
    Finite transition lists can miss high-energy/background polarizability.
    """
    allowed = {'schema', 'excitation_energy_ev', 'transition_dipoles_au',
               'half_width_ev', 'wavelength_nm', 'provenance'}
    if set(payload) != allowed or payload['schema'] != 'nadoc-optical-transitions-v1':
        raise ValueError('Unsupported transition schema/fields.')
    energies = np.asarray(payload['excitation_energy_ev'], dtype=float)
    wavelengths = np.asarray(payload['wavelength_nm'], dtype=float)
    if energies.ndim != 1 or not 1 <= energies.size <= 10000 or not np.all(np.isfinite(energies)) or np.any(energies <= 0):
        raise ValueError('Require 1–10000 finite positive excitation energies in eV.')
    if wavelengths.ndim != 1 or not 1 <= wavelengths.size <= 10000 or not np.all(np.isfinite(wavelengths)) or np.any(
        wavelengths <= 0
    ) or np.any(np.diff(wavelengths) <= 0):
        raise ValueError('Require 1–10000 strictly increasing positive wavelengths in nm.')
    dipoles = finite_array(payload['transition_dipoles_au'], (energies.size, 3), 'real transition dipoles in e*a0')
    widths = finite_array(payload['half_width_ev'], (energies.size,), 'Lorentzian half widths in eV')
    if np.any(widths <= 0):
        raise ValueError('Finite positive half widths are required.')
    # One wavelength at a time bounds working memory independently of the grid.
    energies, widths = energies / HARTREE_EV, widths / HARTREE_EV
    products = dipoles[:, :, None] * dipoles[:, None, :]
    tensors = []
    for wavelength in wavelengths:
        omega = HC_EV_NM / wavelength / HARTREE_EV
        weights = 1 / (energies - omega - 1j * widths) + 1 / (energies + omega + 1j * widths)
        tensors.append(np.einsum('s,sab->ab', weights, products) * BOHR_NM**3)
    tensors = np.array(tensors)
    record = {'units': 'host_normalized_nm3', 'response': 'bare', 'host_index': 1.0,
              'time_convention': 'exp(-i omega t)', 'frame_convention': FRAME_CONVENTION,
              'wavelength_nm': wavelengths.tolist(), 'real': tensors.real.tolist(),
              'imag': tensors.imag.tolist(), 'provenance': payload['provenance'],
              'construction': {'operation': 'real-electric-transition-sum-v1', 'input': payload,
                               'hartree_ev': HARTREE_EV, 'hc_ev_nm': HC_EV_NM, 'bohr_nm': BOHR_NM,
                               'host_policy': 'vacuum only; no solvent or local-field conversion'}}
    tensor_at(record, wavelengths[0], 1.0)
    return record


def main():
    try:
        json.dump(transition_table(json.load(sys.stdin)), sys.stdout, allow_nan=False)
        sys.stdout.write('\n')
    except (ValueError, KeyError, TypeError) as exc:
        print(f'OPTICAL_PARAMETER_INPUT_ERROR: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
