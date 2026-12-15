"""Lossless model storage must fit large scenes without increasing cache limits."""
from dataclasses import replace
import math

import orjson
import pytest

from backend.core.atomistic import Atom,AtomisticModel
from backend.library.corner_model_codec import encode,decode,MAX_ATOMS


def model(count=40):
    atom=Atom(0,'P','P','DT','A',1,0.,-0.,1.2345678901234567,'strand-long-identifier','helix-long-identifier',4,'FORWARD')
    return AtomisticModel([replace(atom,serial=i,bp_index=i//3,seq_num=i//3+1,
                                  x=float(i)*.034,y=(-0. if i%2 else 0.),
                                  crossover_id='join-identity' if i%3 else None,
                                  extra_base_k=i%3 if i%3 else None) for i in range(count)],
                         [(i,i+1) for i in range(count-1)],['preserve warning'])


def test_lossless_roundtrip_preserves_identity_bonds_order_and_signed_zero():
    source=model();restored=decode(orjson.loads(orjson.dumps(encode(source))))
    assert restored==source
    assert [math.copysign(1,a.y) for a in restored.atoms]==[math.copysign(1,a.y) for a in source.atoms]
    assert decode(orjson.loads(orjson.dumps(source)))==source
    assert decode(encode(AtomisticModel([],[])))==AtomisticModel([],[])


def test_compact_cache_accepts_model_that_exceeds_old_json_budget(monkeypatch):
    from backend.library import corner_runtime_store as cache
    source=model(2000);packed=orjson.dumps(encode(source));legacy=orjson.dumps(source)
    assert len(packed)<len(legacy)/3
    monkeypatch.setattr(cache,'LIMIT',len(packed)+1024)
    monkeypatch.setattr(cache,'key_for',lambda _: 'large-model')
    monkeypatch.setattr(cache,'applies',lambda _:True)
    cache.save('large-model',dict(status='validated',model=source))
    assert cache.validated_model(object())==source


def test_invalid_column_length_and_expansion_are_rejected():
    payload=encode(model());payload['count']=MAX_ATOMS+1
    with pytest.raises(ValueError,match='schema'):decode(payload)
    payload=encode(model());payload['columns'][0]={'values':[1]}
    with pytest.raises(ValueError,match='length'):decode(payload)
    payload=encode(model());payload['columns'][0]={'dictionary':['x'],'indices':[9]*payload['count']}
    with pytest.raises(ValueError,match='indices'):decode(payload)


def test_cached_join_roundtrip_preserves_numpy_coordinates(monkeypatch, tmp_path):
    import numpy as np
    from backend.library import corner_runtime_store as cache

    source = model()
    for i, atom in enumerate(source.atoms):
        if i % 2:
            source.atoms[i] = replace(atom, x=np.float64(atom.x), y=np.float64(atom.y),
                                      z=np.float64(atom.z))
    monkeypatch.setenv("NADOC_DISPLAY_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(cache, "key_for", lambda _: "join")
    monkeypatch.setattr(cache, "applies", lambda _: True)
    assert cache.save("join", dict(status="validated", model=source))
    restored = cache.validated_model(object())
    assert restored == source
    assert math.copysign(1, restored.atoms[1].y) == -1
