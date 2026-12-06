"""Analytical optical response checks; synthetic tensors, no authored DNA."""
import copy
import json
import os
import subprocess
import sys

import numpy as np
import pytest

from backend.physics.em_dipoles import electric_green, radiation_dress, solve_dipoles
from backend.physics.em_molecular import FRAME_CONVENTION, analyze, orientation_frame, tensor_at
from backend.physics.em_optical_parameters import BOHR_NM, HARTREE_EV, HC_EV_NM, transition_table


def record():
    return {'units': 'host_normalized_nm3', 'response': 'bare', 'host_index': 1.0,
            'time_convention': 'exp(-i omega t)', 'frame_convention': FRAME_CONVENTION,
            'wavelength_nm': [400., 800.],
            'real': [np.diag([.01, .02, .03]).tolist(), np.diag([.02, .04, .06]).tolist()],
            'imag': [(np.eye(3) * .001).tolist()] * 2,
            'provenance': {'chemical_fragment': 'synthetic mathematical test', 'charge': 0,
                           'method': 'analytic fixture', 'environment': 'vacuum',
                           'source': 'tests/test_em_molecular.py', 'broadening': 'not applicable',
                           'optical_center': 'abstract point', 'frame_definition': 'Cartesian axes',
                           'validation_status': 'synthetic; not DNA parameters'}}


def payload():
    return {'schema': 'nadoc-molecular-optics-v1', 'source': 'abstract one-point optical test',
            'wavelength_nm': 600., 'host_index': 1., 'parameters': {'test': record()},
            'sites': [{'id': 'point', 'parameter': 'test', 'position_nm': [0., 0., 0.],
                       'frame': np.eye(3).tolist()}],
            'illumination': {'direction': [0., 0., 1.], 'real': [1., 0., 0.], 'imag': [0., 0., 0.]}}


def test_frequency_interpolation_and_rotation():
    alpha = tensor_at(record(), 1600 / 3, 1.)
    np.testing.assert_allclose(alpha.real, np.diag([.015, .03, .045]))
    rotation = orientation_frame([0, 1, 0], [0, 0, 1])
    np.testing.assert_allclose(np.diag(rotation @ alpha @ rotation.T).real, [.03, .015, .045])
    data = payload()
    data['sites'][0]['frame'] = rotation.tolist()
    result = analyze(data)
    expected = tensor_at(record(), 600, 1.)[1, 1]
    expected /= 1 - 2j * (2 * np.pi / 600)**3 / 3 * expected
    assert complex(result['dipoles']['real'][0][0], result['dipoles']['imag'][0][0]) == pytest.approx(expected)


def test_green_static_longitudinal_transverse_and_far_field():
    np.testing.assert_allclose(electric_green([2., 0., 0.], 0), np.diag([2., -1., -1.]) / 8)
    k, distance = .1, 1e7
    value = electric_green([distance, 0., 0.], k) * distance * np.exp(-1j * k * distance) / k**2
    np.testing.assert_allclose(value, np.diag([0, 1, 1]), atol=3e-6)


def test_retarded_dimer_against_closed_form():
    wavelength, separation, bare = 500., 2., .02 + .001j
    k = 2 * np.pi / wavelength
    alpha = bare / (1 - 2j * k**3 * bare / 3)
    for axis in (0, 1):
        field = np.zeros((2, 3)); field[:, axis] = 1
        coupling = np.exp(1j * k * separation) * (
            2 * (1 / separation**3 - 1j * k / separation**2) if axis == 0
            else k**2 / separation - 1 / separation**3 + 1j * k / separation**2)
        result = solve_dipoles([[0, 0, 0], [separation, 0, 0]], [np.eye(3) * bare] * 2, field, wavelength)
        np.testing.assert_allclose(result['dipoles'][:, axis], alpha / (1 - alpha * coupling))
        assert result['relative_residual'] < 1e-14


def test_single_lossless_tensor_obeys_optical_theorem():
    k = .1
    alpha = radiation_dress([np.diag([.1, .2, .3])], k)[0]
    # Matrix optical theorem: Im(alpha) = (2 k^3 / 3) alpha† alpha.
    np.testing.assert_allclose((alpha - alpha.conj().T) / (2j), 2 * k**3 / 3 * alpha.conj().T @ alpha)
    zero = solve_dipoles([[0, 0, 0]], [np.zeros((3, 3))], [[1, 0, 0]], 500)
    np.testing.assert_array_equal(zero['dipoles'], 0)


def test_environment_self_reaction_and_offdiagonal_feedback():
    k, bare = 2 * np.pi / 500, .02
    alpha = bare / (1 - 2j * k**3 * bare / 3)
    reaction = np.array([[np.eye(3) * (.1 + .01j)]])
    result = solve_dipoles([[0, 0, 0]], [np.eye(3) * bare], [[1, 0, 0]], 500, scattered_green=reaction)
    assert result['dipoles'][0, 0] == pytest.approx(alpha / (1 - alpha * (.1 + .01j)))
    green = np.zeros((2, 2, 3, 3), dtype=complex)
    green[0, 1] = green[1, 0] = np.eye(3) * .1
    result = solve_dipoles([[0, 0, 0], [2, 0, 0]], [np.eye(3) * bare] * 2,
                           [[1, 0, 0]] * 2, 500, scattered_green=green)
    direct = 2 * np.exp(2j * k) * (1 / 8 - 1j * k / 4)
    np.testing.assert_allclose(result['dipoles'][:, 0], alpha / (1 - alpha * (direct + .1)))


def test_rigid_rotation_covariance():
    positions = np.array([[0., 0., 0.], [2., 1., 0.]])
    tensors = np.array([np.diag([.01, .02, .03])] * 2)
    field = np.array([[1, 0, 0], [0, 1j, 0]])
    rotation = orientation_frame([0, 1, 0], [1, 0, 0])
    original = solve_dipoles(positions, tensors, field, 500)
    rotated = solve_dipoles(positions @ rotation.T, rotation @ tensors @ rotation.T, field @ rotation.T, 500)
    np.testing.assert_allclose(rotated['dipoles'], original['dipoles'] @ rotation.T, atol=1e-15)


@pytest.mark.parametrize('change', [
    {'units': 'atomic_units'}, {'response': 'dressed'}, {'host_index': 1.333},
    {'time_convention': 'exp(+i omega t)'}, {'provenance': {}},
    {'wavelength_nm': [800, 400]}, {'wavelength_nm': [400, 400]},
    {'imag': [(-np.eye(3)).tolist()] * 2},
    {'real': [[[1, 1, 0], [0, 1, 0], [0, 0, 1]]] * 2},
])
def test_parameter_rejections(change):
    with pytest.raises(ValueError):
        tensor_at({**record(), **change}, 600, 1.)


@pytest.mark.parametrize('wavelength', [399, 801, float('nan'), 0])
def test_no_extrapolation(wavelength):
    with pytest.raises(ValueError):
        tensor_at(record(), wavelength, 1.)


def test_frame_and_input_rejections():
    with pytest.raises(ValueError):
        orientation_frame([1, 0, 0], [1, 0, 0])
    for modify in (
        lambda p: p.update(particles=[]),
        lambda p: p['sites'].append(copy.deepcopy(p['sites'][0])),
        lambda p: p['sites'][0].update(frame=np.diag([1, 1, -1]).tolist()),
        lambda p: p['illumination'].update(real=[0, 0, 1]),
        lambda p: p.update(source=''),
    ):
        data = payload(); modify(data)
        with pytest.raises(ValueError):
            analyze(data)


def test_singular_positions_resource_bound_and_reciprocity():
    with pytest.raises(ValueError, match='Coincident'):
        solve_dipoles([[0, 0, 0]] * 2, [np.eye(3)] * 2, [[1, 0, 0]] * 2, 500)
    with pytest.raises(ValueError, match='256'):
        solve_dipoles([[0, 0, 0]] * 257, [], [], 500)
    with pytest.raises(ValueError, match='reciprocity'):
        solve_dipoles([[0, 0, 0]], [np.eye(3)], [[1, 0, 0]], 500,
                       scattered_green=[[[[0, 1, 0], [0, 0, 0], [0, 0, 0]]]])


def test_receipt_replay_and_cli():
    data = payload(); before = copy.deepcopy(data)
    result = analyze(data)
    assert data == before
    assert result == analyze(result['input'])
    env = {**os.environ, 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1'}
    process = subprocess.run([sys.executable, '-m', 'backend.physics.em_molecular'],
                             input=json.dumps(data), text=True, capture_output=True, env=env, timeout=10)
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout) == result
    process = subprocess.run([sys.executable, '-m', 'backend.physics.em_molecular'],
                             input='{}', text=True, capture_output=True, env=env, timeout=10)
    assert process.returncode == 2
    assert 'MOLECULAR_OPTICS_INPUT_OR_SOLVE_ERROR' in process.stderr
    assert process.stdout == ''


def test_transition_tensor_two_poles_units_and_replay():
    data = {'schema': 'nadoc-optical-transitions-v1', 'excitation_energy_ev': [HARTREE_EV],
            'transition_dipoles_au': [[1, 2, 0]], 'half_width_ev': [.01 * HARTREE_EV],
            'wavelength_nm': [2 * HC_EV_NM / HARTREE_EV], 'provenance': record()['provenance']}
    result = transition_table(data)
    expected = (1 / (.5 - .01j) + 1 / (1.5 + .01j)) * BOHR_NM**3
    tensor = tensor_at(result, data['wavelength_nm'][0], 1.)
    np.testing.assert_allclose(tensor, expected * np.outer([1, 2, 0], [1, 2, 0]))
    assert result == transition_table(result['construction']['input'])
    process = subprocess.run([sys.executable, '-m', 'backend.physics.em_optical_parameters'],
                             input=json.dumps(data), text=True, capture_output=True, timeout=10,
                             env={**os.environ, 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1'})
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout) == result
    with pytest.raises(ValueError, match='host'):
        tensor_at(result, data['wavelength_nm'][0], 1.333)
    for change in ({'half_width_ev': [0]}, {'excitation_energy_ev': [-1]},
                   {'transition_dipoles_au': [[float('nan'), 0, 0]]}, {'wavelength_nm': [500, 400]}):
        with pytest.raises(ValueError):
            transition_table({**data, **change})


def test_ill_conditioned_response_rejects():
    # Synthetic environment cancels the x response denominator only.
    alpha = radiation_dress([np.eye(3) * .02], 2 * np.pi / 500)[0]
    reaction = np.zeros((1, 1, 3, 3), dtype=complex)
    reaction[0, 0, 0, 0] = 1 / alpha[0, 0]
    with pytest.raises(ValueError, match='Ill-conditioned'):
        solve_dipoles([[0, 0, 0]], [np.eye(3) * .02], [[1, 0, 0]], 500, scattered_green=reaction)
