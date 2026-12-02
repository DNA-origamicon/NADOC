"""Display transport contracts; fixtures are graphics, not authored molecules."""
import base64
import json
import struct
from types import SimpleNamespace

import numpy as np
import pytest

from backend.rendering.optix_buffers import read_request, write_request, json_buffer
from backend.core.surface_batch_bin import surface_batch_chunks
from backend.core.oxdna_health import pack_surface_bin


def test_binary_request_roundtrip_and_legacy_fallback(tmp_path):
    raw = np.arange(300, dtype='<f4').tobytes()
    data = {'meshes': [{'position': raw, 'index': memoryview(raw)}], 'width': 4}
    source = tmp_path/'frame.json'
    write_request(data, source, source.with_suffix('.buffers'))
    result = read_request(source, True)
    assert bytes(result['meshes'][0]['position']) == raw
    assert bytes(result['meshes'][0]['index']) == raw
    assert len(source.read_bytes()) < 200
    assert json.loads(json.dumps(data, default=json_buffer))['meshes'][0]['position'] == base64.b64encode(raw).decode()
    # Uploaded JSON cannot opt into file reads by embedding descriptors.
    assert read_request(source)['meshes'][0]['position'] == {'$buffer': [0, len(raw)]}


@pytest.mark.parametrize('span', [[-1,4], [0,100], [True,1], [0], 'file'])
def test_invalid_native_spans(tmp_path, span):
    source=tmp_path/'frame.json'
    source.write_text(json.dumps({'$buffer':span}))
    source.with_suffix('.buffers').write_bytes(b'1234')
    with pytest.raises(ValueError, match='span'):
        read_request(source, True)


def test_batch_colors_preserve_float32_without_rgb8_quantization():
    data = {'vertices':np.array([.12345, 1, 2],np.float64), 'faces':np.array([],np.int32),
            'vertex_colors':np.array([.1234,.5678,.9999],np.float32)}
    raw=b''.join(surface_batch_chunks({'7':data}))
    assert struct.unpack_from('<IIII',raw)==(0x4E534231,1,7,len(raw)-16)
    assert raw[16:]==pack_surface_bin(data,float_colors=True,double_vertices=True)
    assert struct.unpack_from('<I',raw,28)[0]==3
    assert np.array_equal(np.frombuffer(raw,'<f8',3,32),data['vertices'])
    assert np.array_equal(np.frombuffer(raw,'<f4',3,56),data['vertex_colors'])


def test_frame_array_payload_matches_json_rounding(monkeypatch):
    from backend.core import surface, oxdna_health as health
    from backend.core.surface import SurfaceMesh
    mesh=SurfaceMesh(vertices=np.array([[.123455, -.123455, 1.999995],[2,3,4]],np.float64),
                     faces=np.array([[0,1,0]],np.int32),vertex_strand_ids=['s','s'],vertex_nuc_ids=['h:0:FORWARD','h:1:FORWARD'])
    monkeypatch.setattr(health,'build_display_model',lambda *a,**kw:SimpleNamespace(atoms=[]))
    monkeypatch.setattr(surface,'figure_surface_from_atoms',lambda *a,**kw:mesh)
    design=SimpleNamespace(strands=[SimpleNamespace(id='s',is_scaffold=False,color='#abcdef')])
    original=health.frame_surface_json(design,{},detail='chimerax')
    arrays=health.frame_surface_json(design,{},detail='chimerax',array_payload=True)
    for key in ('vertices','faces','vertex_colors','vertex_strand_index','vertex_nuc_index'):
        assert isinstance(arrays[key],np.ndarray)
        assert np.array_equal(arrays[key],np.asarray(original[key],dtype=arrays[key].dtype))
    assert pack_surface_bin(original)==pack_surface_bin(arrays)


def test_binary_routes_select_arrays_and_keep_legacy_json(monkeypatch):
    import asyncio
    from backend.api import routes_oxdna as ox, routes_md as md
    from backend.core import oxdna_health as health
    frames={'0':{'vertices':np.array([.12345,0,1],np.float64),'faces':np.array([],np.int32)}}
    seen=[]
    monkeypatch.setattr(ox,'_load_job',lambda _:None)
    monkeypatch.setattr(ox,'_composite_inputs',lambda *a:(None,[1],None))
    monkeypatch.setattr(ox,'_capture_bead_count',lambda _:0)
    monkeypatch.setattr(ox,'_capture_strand_length',lambda _:0)
    monkeypatch.setattr(ox,'_trajectory_work',lambda fn,*a,**kw:fn(*a,**kw))
    def build(*a,**kw):
        seen.append(kw['array_payload'])
        return frames
    monkeypatch.setattr(health,'composite_trajectory_surface',build)
    monkeypatch.setattr(md,'_md_traj_inputs',lambda _:(None,None,[],None))
    async def analysis(*args,**kw):
        seen.append(args[4][-1]);return frames
    monkeypatch.setattr(md,'_run_md_analysis',analysis)
    async def exercise():
        for route,body,args in [(ox.oxdna_frames_surface,ox.OxdnaFramesSurfaceBody(frame_indices=[0]),{}),
                                (md.md_frames_surface_route,md.MdFramesSurfaceBody(frame_indices=[0]),{'request':None})]:
            response=await route('fixture',body,binary=True,**args)
            raw=b''.join([chunk async for chunk in response.body_iterator])
            assert raw==b''.join(surface_batch_chunks(frames))
            assert await route('fixture',body,**args) is frames
    asyncio.run(exercise())
    assert seen==[True,False,True,False]
