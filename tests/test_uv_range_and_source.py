"""UV selection, raw PSF metadata and production-range cache contracts."""
from types import SimpleNamespace
import pytest

from backend.core.uv_frame_range import selected_frames, canonical_range
from backend.core.uv_frame_source import psf_records
from backend.core import uv_crosslinking as uv


def test_production_range_defaults_and_inclusive_interval():
    assert list(selected_frames(10)) == list(range(10))
    assert list(selected_frames(10, dict(start=3,end=10,interval=3))) == [2,5,8]
    assert canonical_range(10,dict(start=1,end=10,interval=1)) is None
    for selection in [dict(start=0),dict(start=11),dict(start=5,end=4),dict(end=11),dict(interval=0)]:
        with pytest.raises(ValueError): selected_frames(10,selection)


def test_selection_is_part_of_result_cache_identity(tmp_path):
    psf=tmp_path/'a.psf';psf.write_text('topology')
    dcd=tmp_path/'a.dcd';dcd.write_text('trajectory')
    design=SimpleNamespace(model_dump_json=lambda:'{}')
    a,source=uv.cache_spec(tmp_path,psf,[dcd],design,dict(start=1,end=9,interval=2))
    b,_=uv.cache_spec(tmp_path,psf,[dcd],design,dict(start=2,end=9,interval=2))
    c,_=uv.cache_spec(tmp_path,psf,[dcd],design)
    assert len({a,b,c})==3
    assert source['frame_range']==dict(start=1,end=9,interval=2)


def test_psf_scans_atom_identity_and_excludes_cross_residue_formed_sites(tmp_path, monkeypatch):
    from backend.core import atomistic_to_nadoc
    monkeypatch.setattr(atomistic_to_nadoc,'load_segid_chain_map',lambda _: {'DNA':'A'})
    path=tmp_path/'a.psf'
    atoms='\n'.join(f'{i+1} DNA {i//2+1} {"THY" if i<2 else "CYT"} C{5+i%2} CT 0 12' for i in range(4))
    path.write_text(f'PSF\n\n4 !NATOM\n{atoms}\n\n0 !NBOND\n')
    assert psf_records(path)==[
        dict(segid='DNA',resid=1,base='T',c5_serial=0,c6_serial=1),
        dict(segid='DNA',resid=2,base='C',c5_serial=2,c6_serial=3)]
    path.write_text(f'PSF\n\n4 !NATOM\n{atoms}\n\n1 !NBOND\n1 3\n')
    assert psf_records(path)==[]
    path.write_text(f'PSF\n\n4 !NATOM\n{atoms.replace("C6", "XX")}\n\n0 !NBOND\n')
    with pytest.raises(ValueError,match='Missing C5/C6'): psf_records(path)


def test_selected_resume_uses_sample_cursor_and_denominator(tmp_path,monkeypatch):
    import MDAnalysis as mda
    from tests.test_uv_crosslinking import sites, coordinates
    visited=[]
    class Trajectory:
        def __len__(self): return 10
        def __getitem__(self,i):
            visited.append(i)
            return SimpleNamespace(positions=coordinates(),dimensions=None)
        def close(self): pass
    monkeypatch.setattr(mda,'Universe',lambda *a:SimpleNamespace(trajectory=Trajectory()))
    monkeypatch.setattr(uv,'pyrimidine_sites',lambda *a:sites())
    selection=dict(start=3,end=10,interval=3)
    first=uv.analyze('fake.psf',['fake.dcd'],None,tmp_path,{},frame_range=selection,frame_limit=1)
    assert first['n_total_frames']==3 and first['n_sampled_frames']==1
    second=uv.analyze('fake.psf',['fake.dcd'],None,tmp_path,{},frame_range=selection)
    assert visited==[2,5,8]
    assert second['complete'] and second['n_sampled_frames']==3
    assert second['frame_range']==selection
    assert all(pair['opportunity']==1 for pair in second['pairs'])


def test_invalid_selection_closes_reader(tmp_path,monkeypatch):
    from backend.core import uv_frame_source
    closed=[]
    reader=SimpleNamespace(n_frames=5,close=lambda:closed.append(True))
    monkeypatch.setattr(uv_frame_source,'frame_source',lambda *a,**k:(reader,[]))
    with pytest.raises(ValueError):
        uv.analyze('x',[],None,tmp_path,{},frame_range=dict(start=7))
    assert closed==[True]
