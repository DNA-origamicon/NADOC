import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.api.routes_em_analysis import router, solver_python
from backend.physics.em_strain import directions, summarize, linewidth


def test_orientation_quadrature():
    bases = list(directions([1,1,0], np.array([[0.,0,0],[1,1,0],[0,0,1]]),'average'))
    assert len(bases)==12
    for basis in bases:
        np.testing.assert_allclose(basis@basis.T, np.eye(3), atol=1e-12)
        assert np.linalg.det(basis)==pytest.approx(1.)
    np.testing.assert_allclose(np.mean([np.outer(b[0], b[0]) for b in bases],axis=0),np.eye(3)/3,atol=1e-12)


def test_bin_means_and_peak_sensitivity():
    waves = np.arange(515,528,dtype=float)
    rows = [dict(strain_pct=s,peak_nm=p,values=np.stack([100-(waves-p)**2,waves*0,waves*0],axis=1))
            for s,p in [(0.,520.),(.1,520.2),(2.,524.)]]
    result = summarize(rows,waves,1,[520,525])
    assert result['bins'][0]['count']==2
    assert result['bins'][0]['peak_nm']==pytest.approx(520.1)
    assert result['bins'][1]['shift_nm']==pytest.approx(3.9)
    assert result['slope_nm_per_pct']==pytest.approx(2.)
    assert result['bins'][1]['sd'] is None
    assert linewidth([0,1,2],[1,4,1])==pytest.approx(4/3)


def test_strain_contract_and_engine():
    app=FastAPI()
    app.include_router(router)
    url='/em-analysis/strain/01234567-0123-4012-8000-012345678901'
    frames=[dict(frame_index=i, gauge_vector_nm=[d,0,0], particles=[
        dict(id='a',center_nm=[0,0,0],diameter_nm=10),
        dict(id='b',center_nm=[d,0,0],diameter_nm=10)]) for i,d in [(2,11.5),(5,12.)]]
    payload=dict(frames=frames, shell={'model':'none'}, orientation='longitudinal',
                 start_nm=500, stop_nm=550, step_nm=5, ratio_nm=[520,540], bin_pct=1)
    with TestClient(app) as c:
        for invalid in [dict(frames=frames[::-1]),dict(reference_nm=0),dict(ratio_nm=[200,210])]:
            assert c.post(url,json={**payload,**invalid}).status_code==422
        if not solver_python():
            pytest.skip('Optional isolated EM engine unavailable')
        response=c.post(url,json=payload)
        assert response.status_code==200,response.text[:500]
        result=response.json()
        assert result['gap_warning'] and result['reference_nm']==11.5
        series=result['modes']['longitudinal']
        assert len(series['bins'])==2 and series['frames'][1]['strain_pct']==pytest.approx(50/11.5)
        assert series['frames'][0]['gap_nm']==1.5
        assert c.get(url).json()=={}
        comparison=c.post(url,json={**payload,'orientation':'compare','frames':frames[:1],'step_nm':50})
        assert comparison.status_code==200,comparison.text[:500]
        modes=comparison.json()['modes']
        assert set(modes)=={'average','longitudinal','transverse'}
        for mode in modes.values():
            assert mode['slope_nm_per_pct'] is None
            assert mode['bins'][0]['peak_nm'] is None
            assert np.all(np.array(mode['ensemble_mean'])>0)
