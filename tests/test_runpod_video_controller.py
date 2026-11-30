from contextlib import asynccontextmanager
from types import SimpleNamespace
import asyncio
import json

import pytest
from experiments.runpod_video import pod_controller as controller


def test_watchdog_failure_terminates_owned_pod_and_closes_ledger(tmp_path, monkeypatch):
    home=tmp_path/'home';(home/'.ssh').mkdir(parents=True)
    (home/'.ssh/id_ed25519.pub').write_text('public-test-key')
    monkeypatch.setattr(controller.Path,'home',lambda:home)
    monkeypatch.setattr(controller,'resolve_api_key',lambda:SimpleNamespace(value='test'))
    async def stock(_):
        return {'GPU':{'stock':'High','on_demand':.89}}
    monkeypatch.setattr(controller,'fetch_gpu_stock',stock)
    terminated=[]
    class Client:
        def __init__(self,*args,**kwargs): pass
        @asynccontextmanager
        async def pod(self,payload,on_created,**kwargs):
            try:
                on_created(SimpleNamespace(id='owned-test',cost_per_hr=.89))
                yield None
            finally: terminated.append('owned-test')
        async def terminate_pod(self,pod_id,**kwargs): terminated.append(pod_id)
        async def list_pods(self): return []
        async def aclose(self): pass
    monkeypatch.setattr(controller,'RunpodClient',Client)
    def fail(**kwargs): raise RuntimeError('watchdog unavailable')
    monkeypatch.setattr(controller,'start_watchdog_service',fail)
    bundle=tmp_path/'bundle';bundle.mkdir();(bundle/'service.py').write_text('# test')
    args=SimpleNamespace(output=tmp_path/'audit',bundle=bundle,gpu='GPU')
    with pytest.raises(RuntimeError,match='watchdog unavailable'):
        asyncio.run(controller.main(args))
    assert terminated and set(terminated)=={'owned-test'}
    state=json.loads((args.output/'state.json').read_text())
    assert state['provider_absent'] is True
    rows=json.loads((tmp_path/'video-campaign-ledger.json').read_text())
    assert rows[0]['ended_at'] is not None
