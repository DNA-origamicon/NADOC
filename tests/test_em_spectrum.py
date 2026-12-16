from types import SimpleNamespace

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import routes_em_analysis as routes
from backend.physics.em_analysis import analysis_geometry, checked_shell, gap_warning
from backend.physics.em_spectrum import converged_sections, wavelengths


def pair(gap):
    return [dict(id=str(i), diameter_nm=10, center_nm=[x, 0, 0]) for i, x in enumerate([0, 10 + gap])]


def test_gap_policy():
    for g in [0, -0.1]:
        with pytest.raises(ValueError, match='touch or overlap'):
            analysis_geometry(pair(g))
    assert not gap_warning([2])
    for g in [.05, .8, 1.99]:
        centers, radii, *_, gaps = analysis_geometry(pair(g))
        assert 'Classical' in gap_warning(gaps)
        with pytest.raises(ValueError, match='shells overlap'):
            checked_shell(pair(g), {'shell': {'model': 'manual', 'thickness_nm': 1}}, centers, radii)


def test_grid_and_convergence():
    np.testing.assert_allclose(wavelengths(400, 411, 5), [400, 405, 410, 411])
    np.testing.assert_allclose(wavelengths(400, 400.3, .1), [400, 400.1, 400.2, 400.3])
    def solve(order):
        s = 1 if order == 4 else 1.1
        return SimpleNamespace(cross_sections=lambda: SimpleNamespace(extinction=100, scattering=s, absorption=100-s))
    assert converged_sections(solve, [4, 6, 8], 500)['multipole_order'] == 8
    with pytest.raises(ValueError, match='converge'):
        converged_sections(solve, [4, 6], 500)


def test_spectrum_route():
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        url = '/em-analysis/spectrum'
        payload = dict(particles=pair(1.5), start_nm=520, stop_nm=521, step_nm=1)
        for invalid in [dict(step_nm=0), dict(start_nm=522), dict(stop_nm=2000)]:
            assert client.post(url, json={**payload, **invalid}).status_code == 422
        if not routes.solver_python():
            pytest.skip('Optional EM engine unavailable')
        response = client.post(url, json=payload)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result['gap_warning'] and len(result['samples']) == 2
        for row in result['samples']:
            assert row['extinction_nm2'] == pytest.approx(row['absorption_nm2'] + row['scattering_nm2'])
            assert row['absorption_nm2'] > row['scattering_nm2'] > 0


def test_rayleigh_limit_and_small_gap_map():
    from backend.physics.em_analysis import gold_permittivity
    if not routes.solver_python():
        pytest.skip('Optional EM engine unavailable')
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as client:
        sphere = {**pair(1)[0], 'diameter_nm': 5}
        result = client.post('/em-analysis/spectrum', json=dict(
            particles=[sphere], start_nm=520, stop_nm=521, step_nm=1)).json()
        sample = result['samples'][0]
        k = 2 * np.pi * 1.333 / 520
        eps, medium = gold_permittivity(520), 1.333**2
        alpha = 4 * np.pi * 2.5**3 * (eps - medium) / (eps + 2 * medium)
        assert sample['extinction_nm2'] == pytest.approx(k * alpha.imag, rel=.02)
        assert sample['scattering_nm2'] == pytest.approx(k**4 * abs(alpha)**2 / (6*np.pi), rel=.02)
        field = client.post('/em-analysis/solve', json=dict(particles=pair(1.5), resolution=25))
        assert field.status_code == 200, field.text[:300]
        assert field.json()['gap_warning']


def test_peak_fit_uses_wavelengths_and_rejects_unresolved_maxima():
    from backend.physics.em_spectrum import fit_peak

    def rows(xs):
        return [dict(wavelength_nm=x, extinction_nm2=200-(x-522.3)**2) for x in xs]

    fit = fit_peak(rows([510, 515, 520, 525, 529]))
    assert fit['center_nm'] == pytest.approx(522.3)
    assert fit['height_nm2'] == pytest.approx(200)
    assert fit_peak(rows([510, 515, 520, 525])) is None
    assert fit_peak(rows([501, 502, 503, 504, 505])) is None
    assert fit_peak([dict(wavelength_nm=x, extinction_nm2=1) for x in range(8)]) is None


def test_isolated_spectra_match_single_sphere_and_group_sizes():
    if not routes.solver_python():
        pytest.skip('Optional EM engine unavailable')
    app = FastAPI()
    app.include_router(routes.router)
    particles = pair(6) + [dict(id='other', diameter_nm=15, center_nm=[50, 0, 0])]
    settings = dict(start_nm=500, stop_nm=550, step_nm=5,
                    shell=dict(model='manual', thickness_nm=1, refractive_index=1.6))
    with TestClient(app) as client:
        url = '/em-analysis/spectrum'
        groups = client.post(url, json=dict(**settings, particles=particles, isolated_only=True)).json()['isolated']
        assert [(g['diameter_nm'], g['count']) for g in groups] == [(10, 2), (15, 1)]
        single = client.post(url, json=dict(**settings, particles=particles[:1])).json()
        assert groups[0]['samples'] == single['samples']
        assert groups[0]['peak_fit'] == single['peak_fit']
        assert groups[1]['samples'] != single['samples']
