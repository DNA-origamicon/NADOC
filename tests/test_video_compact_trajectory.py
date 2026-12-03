"""Lossless compact playback and cloud capability boundaries."""
import json
from pathlib import Path
import numpy as np
import pytest
from backend.video.compact_trajectory import CompactReader, metadata
from backend.video.models import VideoSpec
from backend.core.md_trajectory import _DcdPrefixFile, _dcd_complete_frame_count, composite_raw_frame_map
from backend.core.md_prefix_cache import cache_prefix_chain


def test_sparse_prefix_preserves_indices_cells_and_rejects_missing(tmp_path):
    path = tmp_path/'sample.dcd'
    xyz = np.arange(12, dtype=np.float32).reshape(4, 3)
    dims = np.array([30., 31., 32., 90., 90., 90.])
    with path.open('wb') as stream:
        np.savez_compressed(stream, **{'0':xyz, 'cell_0':dims, '900':xyz+1, 'cell_900':np.array([])})
    Path(str(path)+'.compact.json').write_text(json.dumps(dict(version=1,n_frames=1000,prefix_atoms=4,first_step=5)))
    assert _dcd_complete_frame_count(path) == 1000
    assert composite_raw_frame_map([('a','md',path)],stride=100) == list(range(0,1000,100))
    reader = _DcdPrefixFile(path, 3)
    try:
        np.testing.assert_array_equal(reader.frame(0)[0], xyz[:3])
        np.testing.assert_array_equal(reader.frame(0)[1], dims)
        np.testing.assert_array_equal(reader.frame(900)[0], (xyz+1)[:3])
        assert reader.frame(900)[1] is None
        with pytest.raises(ValueError,match='not included'):reader.frame(100)
        chain = type('Chain', (), {'readers':[reader]})()
        assert cache_prefix_chain(chain).readers[0] is reader
    finally:reader.close()
    with pytest.raises(ValueError,match='solvent'):CompactReader(path,5)


def test_cloud_namd_supported_but_other_dependencies_remain_blocked():
    data=dict(document={},animation={'keyframes':[dict(hold_duration_s=1,trajectory_job_id='job',trajectory_engine='namd')]},appearance={},frame_count=3)
    assert VideoSpec.model_validate(data).execution == 'cloud'
    for extra in [dict(trajectory_engine='oxdna'),dict(trajectory_show_ions=True),dict(trajectory_include_em=True),dict(feature_log_index=0)]:
        changed={**data,'animation':{'keyframes':[{**data['animation']['keyframes'][0],**extra}]}}
        with pytest.raises(ValueError):VideoSpec.model_validate(changed)


def test_unknown_format_fails_closed(tmp_path):
    path=tmp_path/'sample.dcd'
    path.with_name(path.name+'.compact.json').write_text('{"version":999}')
    with pytest.raises(ValueError,match='version'):metadata(path)


def test_plan_keeps_stride_across_continuations_and_bounds(monkeypatch, tmp_path):
    from backend.video import compact_trajectory as compact
    import backend.core.md_trajectory as md
    a=tmp_path/'a.dcd';b=tmp_path/'b.dcd';a.write_bytes(b'a');b.write_bytes(b'b')
    monkeypatch.setattr(compact,'inputs',lambda *_:(None,tmp_path,[('stage','md',a),('stage','md',b)]))
    monkeypatch.setattr(md,'_dcd_complete_frame_count',lambda p:1001 if p==a else 999)
    s=VideoSpec(document={},animation={'keyframes':[dict(hold_duration_s=1,trajectory_job_id='test',trajectory_engine='namd',trajectory_stride=100,trajectory_frame_start=13,trajectory_frame_end=10)]},appearance={},frame_count=3)
    result=compact.plan(s,tmp_path)[0]
    # Never flatten a per-segment stride into a global stride.
    assert 1001 in result['frames'] and 1101 in result['frames']
    assert 1100 not in result['frames']
    assert result['source_frames']==2000
    assert 0 in result['frames']
    monkeypatch.setattr(compact,'MAX_FRAMES',2)
    with pytest.raises(ValueError,match='narrow'):compact.plan(s,tmp_path)


def test_compact_workspace_never_schedules_full_analysis(tmp_path, monkeypatch):
    from backend.core import trajectory_precompute as precompute
    (tmp_path/'compact-video.json').write_text('{"version":1}')
    monkeypatch.setattr(precompute._QUEUE, 'put', lambda _:pytest.fail('analysis scheduled'))
    precompute.schedule(object(),tmp_path,'md')
