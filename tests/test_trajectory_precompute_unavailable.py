"""Missing MD mappings must not cause a recurring unattended worker failure."""
import json
import queue
from types import SimpleNamespace

from backend.core import trajectory_precompute as worker


def test_missing_mapping_is_diagnosed_once_and_repaired_inputs_retry(tmp_path, monkeypatch, caplog):
    from backend.core.md_job import MdJob
    from backend.api import routes_md, routes_md_metrics as metrics
    from backend.core import md_trajectory

    (tmp_path / 'job.json').write_text('{}')
    package = tmp_path / 'package'
    package.mkdir()
    psf, pdb = package / 'system.psf', package / 'system.pdb'
    psf.touch(); pdb.touch()
    design = object()
    job = SimpleNamespace(status=SimpleNamespace(value='completed'), job_id='test', job_dir=lambda _: tmp_path)
    monkeypatch.setattr(MdJob, 'load', lambda *a: job)
    monkeypatch.setattr(metrics, '_job_inputs', lambda *a: (psf, pdb, [], design))
    monkeypatch.setattr(routes_md, '_md_snapshot_design', lambda *a: design)
    calls = []
    for name in ['md_rmsf', 'md_rmsf_atomistic', 'md_rmsf_surface']:
        monkeypatch.setattr(md_trajectory, name, lambda *a, **kw: calls.append('flex'))
    def compute(*a):
        calls.append('metrics')
        (tmp_path / 'analysis_cache' / 'result.json').write_text('{}')
        metrics._RUNS['precompute'] = {'state':'done', 'result':{'ready':True}}
    monkeypatch.setattr(metrics, '_compute', compute)
    worker.prepare(tmp_path, 'md', 'test')
    worker.prepare(tmp_path, 'md', 'test')
    assert not calls
    assert len([r for r in caplog.records if 'precompute skipped' in r.message]) == 1
    assert worker._unavailable(tmp_path)
    assert not worker._prepared(tmp_path)  # Never misrepresent missing data as success.
    monkeypatch.delenv('NADOC_PRECOMPUTE_WORKER', raising=False)
    monkeypatch.setattr(worker, '_QUEUE', queue.Queue())
    monkeypatch.setattr(worker, '_PENDING', set())
    monkeypatch.setattr(worker, '_RECENT', {})
    monkeypatch.setattr(worker, '_THREAD', SimpleNamespace(is_alive=lambda: True))
    worker.schedule(job, tmp_path, 'md')
    assert worker._QUEUE.empty()
    # Real supported replica manifest path supplies the missing mapping.
    (package / 'manifest.json').write_text(json.dumps({'charge_audit': {'segments':[{'segid':'D000','chain_id':'A'}]}}))
    assert not worker._unavailable(tmp_path)
    worker.schedule(job, tmp_path, 'md')
    assert worker._QUEUE.qsize() == 1
    worker.prepare(tmp_path, 'md', 'test')
    assert calls == ['flex', 'flex', 'flex', 'metrics']
    assert worker._prepared(tmp_path)
    assert not (tmp_path / 'analysis_cache' / 'unavailable.json').exists()


def test_changed_inputs_cannot_publish_stale_unavailable_marker(tmp_path):
    from backend.core.trajectory_cache import VERSION
    (tmp_path / 'analysis_cache').mkdir()
    stamp = json.dumps([VERSION, worker._source_stamp(tmp_path)])
    (tmp_path / 'manifest.json').write_text('{}')
    worker._record_unavailable(tmp_path, 'missing mapping', stamp)
    assert not worker._unavailable(tmp_path)
    assert not (tmp_path / 'analysis_cache' / 'unavailable.json').exists()
