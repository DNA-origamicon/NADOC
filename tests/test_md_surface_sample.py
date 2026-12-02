import copy
import pytest
from backend.core.md_surface_sample import sample_atoms, SurfaceSample


def test_sample_interpolates_atoms_without_retaining_old_surface_contacts():
    frames = {i: [dict(serial=1, x=0., y=0., z=0.),
                  dict(serial=2, x=float(i), y=0., z=0.)] for i in range(4)}
    original = copy.deepcopy(frames)
    sample = dict(to=2, t=.5, before=0, after=3)
    atoms = sample_atoms(frames.__getitem__, 1, sample)
    assert atoms[0]['x'] == 0
    assert atoms[1]['x'] == 1.5
    assert frames == original
    assert sample_atoms(frames.__getitem__, 1, {**sample, 't': 0}) == frames[1]
    assert sample_atoms(frames.__getitem__, 1, {**sample, 't': 1}) == frames[2]


def test_curved_sample_and_missing_neighbors():
    frames = {i: [dict(serial=1, x=x, y=0., z=0.)] for i, x in enumerate([0., 1., 1., 0.])}
    assert sample_atoms(frames.__getitem__, 1, dict(to=2,t=.5,before=0,after=3))[0]['x'] == 1.125
    assert sample_atoms(frames.__getitem__, 1, dict(to=2,t=.5))[0]['x'] == 1
    frames[2][0]['serial'] = 2
    with pytest.raises(ValueError, match='identities'):
        sample_atoms(frames.__getitem__, 1, dict(to=2,t=.5))


@pytest.mark.parametrize('sample',[dict(to=-1,t=.5),dict(to=1,t=2),dict(to=1,t=float('nan'))])
def test_invalid_samples(sample):
    with pytest.raises(ValueError): SurfaceSample.model_validate(sample)


def test_surface_builder_remeshes_interpolated_atoms(monkeypatch):
    import numpy as np
    from backend.core import md_trajectory as md, surface
    from backend.core.surface import SurfaceMesh
    frames = {i: [dict(serial=1, x=float(i), y=0., z=0., element='C')] for i in range(3)}
    monkeypatch.setattr(md, '_build_md_nadoc_ctx', lambda *a, **kw: {'n_frames': 3})
    monkeypatch.setattr(md, 'composite_raw_frame_map', lambda *a: [0, 1, 2])
    monkeypatch.setattr(md, '_extract_md_atoms_frame', lambda ctx, i: frames[i])
    seen = []
    def mesh(atoms, *a, **kw):
        seen.append(atoms[0].x)
        return SurfaceMesh(np.array([[atoms[0].x,0.,0.]]), np.empty((0,3),dtype=int), ['s'], ['h:0:FORWARD'])
    monkeypatch.setattr(surface, 'figure_surface_from_atoms', mesh)
    result = md.md_frames_surface(None, [], None, None, [0], detail='chimerax', sample=dict(to=1,t=.5,after=2))
    assert seen == [.5]
    assert result['0']['vertices'] == [.5,0.,0.]


def test_route_forwards_sample_and_rejects_invalid_weight(monkeypatch):
    import asyncio
    from backend.api import routes_md as md
    monkeypatch.setattr(md, '_md_traj_inputs', lambda _: (None,None,[],None))
    received = []
    async def run(*args, **kw):
        received.append(args[4])
        return {}
    monkeypatch.setattr(md, '_run_md_analysis', run)
    body = md.MdFramesSurfaceBody(frame_indices=[37], stride=100, detail='chimerax',
                                  sample=dict(to=38,t=.5,before=36,after=39))
    assert asyncio.run(md.md_frames_surface_route('job',body,None)) == {}
    assert received[0][-1] == dict(to=38,t=.5,before=36,after=39)
    assert received[0][10:13] == (100,'chimerax',False)
    with pytest.raises(ValueError):
        md.MdFramesSurfaceBody(frame_indices=[37], sample=dict(to=38,t=1.1))


@pytest.mark.parametrize('fail', [False, True])
def test_surface_request_closes_trajectory_even_on_failure(monkeypatch, fail):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from backend.core import md_trajectory as md
    close = Mock()
    ctx = dict(n_frames=1, universe=SimpleNamespace(trajectory=SimpleNamespace(close=close)))
    monkeypatch.setattr(md, '_build_md_nadoc_ctx', lambda *a, **kw: ctx)
    def frame_map(*args):
        if fail:
            raise ValueError('bad trajectory')
        return [0]
    monkeypatch.setattr(md, 'composite_raw_frame_map', frame_map)
    if fail:
        with pytest.raises(ValueError, match='bad trajectory'):
            md.md_frames_surface(None, [], None, None, [])
    else:
        assert md.md_frames_surface(None, [], None, None, []) == {}
    close.assert_called_once_with()
