"""Temporal surface transport, topology changes, and bounded solved-field storage."""
import numpy as np
from backend.core.surface_temporal import SolvedField, interpolated_field, clear_cache


def test_translated_solved_surface_follows_atoms_without_crossfade_ghosts():
    atoms = np.array([[0.,0.,0.],[.1,0,0],[0,.1,0],[0,0,.1]])
    radii = np.full(4, .17)
    shift = np.array([1., .5, -.25])  # exceeds the shell diameter
    t = .37
    source = SolvedField(atoms, radii, .05, .06)
    current = atoms + t * shift
    sampler = interpolated_field(current, atoms, atoms + shift, radii, t, .05, .06)
    low, high = np.array([-2,-4,-8]), np.array([15,12,8])
    points = (np.indices(tuple(high-low+1)).reshape(3,-1).T + low) * .05
    # Both solved endpoints become the same field after inverse transport.
    expected = source.sample(points - t * shift)
    actual = sampler(low, high).ravel()
    np.testing.assert_allclose(actual, expected, atol=3e-6)
    assert actual.max() > .9


def test_solved_tiles_are_continuous_across_boundaries():
    atoms = np.array([[3.2,0.,0.],[3.3,0,0],[3.2,.1,0],[3.2,0,.1]])
    field = SolvedField(atoms, np.full(4,.17), .05, .06)
    left = field.tile(np.array([0,0,0]))
    right = field.tile(np.array([1,0,0]))
    np.testing.assert_array_equal(left[-1], right[0])


def test_separated_solved_contacts_can_open_without_persistent_triangles():
    from backend.core.surface_tiled import continuous_cloud_surface
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    cluster = np.array([[0.,0,0],[.05,0,0],[0,.05,0],[0,0,.05]])
    first = np.concatenate([cluster + [-.12,0,0], cluster + [.12,0,0]])
    last = np.concatenate([cluster + [-.6,0,0], cluster + [.6,0,0]])
    radii = np.full(8,.17)
    t = .9
    current = (1-t)*first+t*last
    mesh = continuous_cloud_surface(current,radii,
        field_sampler=interpolated_field(current,first,last,radii,t,.05,.06))
    edges = mesh.faces[:,[0,1,1,2,2,0]].reshape(-1,2)
    graph = coo_matrix((np.ones(len(edges)),(edges[:,0],edges[:,1])),shape=(len(mesh.vertices),)*2)
    assert connected_components(graph,directed=False,return_labels=False)==2
    assert np.linalg.norm(mesh.vertices[edges[:,0]]-mesh.vertices[edges[:,1]],axis=1).max() < .1


def test_endpoint_tile_cache_is_bounded(monkeypatch):
    from backend.core import surface_temporal as temporal
    clear_cache()
    monkeypatch.setattr(temporal,'_CACHE_BYTES',2*65**3*4)
    field = SolvedField(np.zeros((4,3)),np.full(4,.17),.05,.06)
    for x in range(6):field.tile(np.array([x,0,0]))
    assert len(temporal._CACHE)==2
    assert sum(x.nbytes for x in temporal._CACHE.values())<=temporal._CACHE_BYTES
    clear_cache()


def test_stationary_field_does_not_change_with_fraction():
    atoms = np.array([[0.,0.,0.],[.1,0,0],[0,.1,0],[0,0,.1]])
    radii = np.full(4,.17)
    low, high = np.full(3,-6), np.full(3,8)
    first = interpolated_field(atoms,atoms,atoms,radii,.13,.05,.06)(low,high)
    last = interpolated_field(atoms,atoms,atoms,radii,.81,.05,.06)(low,high)
    np.testing.assert_array_equal(first,last)


def test_temporal_mesh_keeps_strand_shells_independent():
    from backend.core.surface import compute_split_surfaces_from_cloud
    atoms = np.array([[0.,0.,0.],[.1,0,0],[0,.1,0],[0,0,.1]])
    points = np.concatenate([atoms,atoms])
    mesh = compute_split_surfaces_from_cloud(points,np.full(8,.17),['a']*4+['b']*4,
        continuous_field=True,temporal_positions=(points-.02,points+.02,.5))
    owners = np.asarray(mesh.vertex_strand_ids)
    assert set(owners)=={'a','b'}
    assert np.all(owners[mesh.faces[:,0]]==owners[mesh.faces[:,1]])
    assert np.all(owners[mesh.faces[:,0]]==owners[mesh.faces[:,2]])


def test_stationary_interpolation_preserves_exact_still_surface_detail():
    from backend.core.surface_tiled import continuous_cloud_surface
    atoms = np.array([[0.,0.,0.],[.1,0,0],[0,.1,0],[0,0,.1]])
    radii = np.full(4,.17)
    exact = continuous_cloud_surface(atoms,radii)
    sampled = continuous_cloud_surface(atoms,radii,
        field_sampler=interpolated_field(atoms,atoms,atoms,radii,.37,.05,.06))
    np.testing.assert_allclose(exact.vertices,sampled.vertices,atol=1e-6)
    np.testing.assert_array_equal(exact.faces,sampled.faces)
