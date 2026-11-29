"""Preserve the existing raw CAD JSON wire contract without deprecation warnings."""
import json
import warnings

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.json_response import ORJSONResponse


def test_raw_numpy_json_preserves_options_headers_and_status():
    with warnings.catch_warnings():
        warnings.simplefilter('error', DeprecationWarning)
        response = ORJSONResponse({1: np.array([1.25, np.nan, np.inf]), 'text': 'α'},
                                  status_code=201, headers={'x-test': 'yes'})
    assert json.loads(response.body) == {'1': [1.25, None, None], 'text': 'α'}
    assert response.status_code == 201
    assert response.headers['x-test'] == 'yes'
    assert response.headers['content-type'] == 'application/json'
    assert int(response.headers['content-length']) == len(response.body)


def test_default_response_and_explicit_response_in_app():
    app = FastAPI(default_response_class=ORJSONResponse)
    @app.get('/default')
    def default():
        return {'ready': True}
    @app.get('/raw')
    def raw():
        return ORJSONResponse({'positions': np.array([[1., 2., 3.]])})
    with warnings.catch_warnings():
        warnings.simplefilter('error', DeprecationWarning)
        with TestClient(app) as client:
            assert client.get('/default').json() == {'ready': True}
            assert client.get('/raw').json() == {'positions': [[1., 2., 3.]]}
