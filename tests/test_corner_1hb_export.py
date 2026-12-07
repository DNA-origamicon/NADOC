"""Software-only package fixtures: no authored molecular structures."""
import gzip
import json
import sqlite3

import numpy as np
import pytest

from experiments.corner_per_helix_package import sha
from scripts.export_corner_1hb_campaign import export


def fixture(root,*,pierced=False,queued=False):
    (root/'manifest.json').write_text('{}')
    spec=dict(family='hc',angle=60,incoming=0,outgoing=1,polarity='FORWARD')
    with sqlite3.connect(root/'queue.sqlite3') as con:
        con.execute('CREATE TABLE cases(name TEXT,spec TEXT,status TEXT,seconds REAL)')
        con.execute('INSERT INTO cases VALUES(?,?,?,?)',('fixture',json.dumps(spec),'queued' if queued else 'solved',1.))
    case=root/'cases'/'fixture';case.mkdir(parents=True)
    verdict=dict(passed=True,strict=dict(passed=True),whole=dict(clashes=[],piercings=[]),
                 isolated=dict(clashes=[],piercings=[{}] if pierced else []))
    (case/'report.json').write_text(json.dumps(dict(final_audit=verdict,anchor_keys=[],fit_keys=[])))
    (case/'recipe.json').write_text(json.dumps(dict(construction={'software_fixture':True})))
    np.savez_compressed(case/'coordinates.npz',canonical_anchor=np.empty((0,3)),canonical_fit=np.empty((0,3)))
    files={p.name:sha(p) for p in case.iterdir()}
    (case/'complete.json').write_text(json.dumps(dict(status='solved',independently_replayed=True,files=files)))


def test_export_requires_finished_enumeration(tmp_path):
    fixture(tmp_path,queued=True)
    with pytest.raises(ValueError,match='Finish'):export(tmp_path)
    assert not (tmp_path/'library').exists()


def test_export_rechecks_isolated_piercing_even_with_positive_aggregate(tmp_path):
    fixture(tmp_path,pierced=True)
    with pytest.raises(AssertionError):export(tmp_path)
    assert not (tmp_path/'library').exists()


def test_export_keeps_condition_mapping_and_numeric_hashes(tmp_path):
    fixture(tmp_path)
    result=export(tmp_path)
    assert result['coverage']['counts']=={'solved':1}
    for name,digest in result['shards']['hc-a60'].items():
        assert sha(tmp_path/'library'/name)==digest
    meta=json.loads(gzip.decompress((tmp_path/'library/hc-a60.json.gz').read_bytes()))
    assert meta['classes'][0]['sources'][0]['condition']['outgoing']==1
