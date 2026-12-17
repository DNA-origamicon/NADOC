"""Print-time geometry only. These fixtures are binary masks, never authored parts."""

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import routes_export_3dprint as routes
from backend.core.print_repair import reinforce, verify_manifold
from backend.core.print_scene import PrintScene
from backend.core.print_surface import PrintVolume
from backend.core.surface import SurfaceMesh, meshes_from_labels
from tests.test_print_surface import _vertices


def volume(grid):
    return PrintVolume(grid, np.zeros(3), 1.0, [], None, [])


def filament():
    x, y, z = np.ogrid[:121, :35, :35]
    r = (y - 17) ** 2 + (z - 17) ** 2
    return (
        ((x - 17) ** 2 + r <= 144)
        | ((x - 103) ** 2 + r <= 144)
        | ((x >= 17) & (x <= 103) & (r <= 1))
    )


def test_selective_growth_keeps_spheres_and_world_frame():
    mask = filament()
    solid = volume(mask)
    assert reinforce(solid, 0, 111) == 0
    assert solid.grid is mask
    assert reinforce(solid, 6, 111) > 0
    pad = int(-solid.origin[0])
    crop = solid.grid[pad:-pad, pad:-pad, pad:-pad]
    assert crop[mask].all()
    assert np.array_equal(crop[:25], mask[:25])
    assert np.array_equal(crop[96:], mask[96:])
    assert crop[60].sum() > mask[60].sum()
    mesh = solid.surface(15)
    verify_manifold(mesh, 1)
    waist = mesh.vertices[np.abs(mesh.vertices[:, 0] - 60) < 3]
    assert np.min(np.ptp(waist, axis=0)[1:]) >= 6


def test_requested_print_scale_changes_which_features_grow():
    assert reinforce(volume(filament()), 1, 200) == 0
    assert reinforce(volume(filament()), 1, 20) > 0
    assert reinforce(volume(np.pad(np.ones((30, 30, 30), bool), 3)), 4, 30) == 0


def test_reinforced_mesh_is_written_and_scaled(monkeypatch):
    import backend.core.print_surface as surfaces

    monkeypatch.setattr(routes, "_print_scene", lambda asm: PrintScene("test"))
    monkeypatch.setattr(
        surfaces, "rasterize", lambda *args, **kwargs: volume(filament())
    )
    response = routes.export_surface_stl(target_mm=111, min_thickness_mm=6)
    assert "6 mm target reinforced" in response.headers["X-NADOC-Print"]
    xyz = _vertices(response.body)
    assert np.ptp(xyz, axis=0).max() == pytest.approx(111, abs=0.001)
    assert np.ptp(xyz[abs(xyz[:, 0] - 60) < 3], axis=0)[1] >= 6


@pytest.mark.parametrize("width", [-1, 200, float("inf"), float("nan")])
def test_bad_thickness_rejected_before_build(width):
    with pytest.raises(HTTPException) as e:
        routes.export_surface_stl(min_thickness_mm=width)
    assert e.value.status_code == 422


def test_ambiguous_saddles_are_closed_in_both_formats():
    # A repeated checkerboard forces diagonal contacts along all three axes.
    grid = np.pad(np.random.default_rng(23).random((18, 18, 18)) < 0.5, 1)
    verify_manifold(volume(grid).surface(0), 1)
    labels = np.full(grid.shape, -1)
    labels[1:-1, 1:-1, 1:-1] = grid[1:-1, 1:-1, 1:-1]
    parts = meshes_from_labels(labels, 2, 1, np.zeros(3), 0, method="lorensen")
    for part in parts:
        verify_manifold(part, 1)


def test_bowtie_fails_even_with_two_faces_per_edge():
    vertices = np.array(
        [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [-1, 0, 0], [0, -1, 0], [0, 0, -1]]
    )
    f = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 1], [1, 3, 2]])
    faces = np.vstack([f, np.where(f == 0, 0, f + 3)])
    with pytest.raises(ValueError, match="Pinched"):
        verify_manifold(SurfaceMesh(vertices, faces, []), 1)
    with pytest.raises(ValueError, match="edge"):
        verify_manifold(SurfaceMesh(vertices, faces[:-1], []), 1)


def test_collapsed_smoothing_retries_and_checks_serialized_incidence(monkeypatch):
    import backend.core.print_surface as surfaces

    original = PrintVolume.surface

    def collapse(self, smooth):
        mesh = original(self, smooth)
        if smooth:
            mesh.vertices[0] = mesh.vertices[1]
        return mesh

    monkeypatch.setattr(PrintVolume, "surface", collapse)
    monkeypatch.setattr(routes, "_print_scene", lambda asm: PrintScene("test"))
    monkeypatch.setattr(
        surfaces, "rasterize", lambda *args, **kwargs: volume(filament())
    )
    response = routes.export_surface_stl()
    assert "smoothing skipped" in response.headers["X-NADOC-Print"]
    # STL uses coordinate triples instead of shared indices. Re-weld the
    # actual emitted float32 triples and count edges independently.
    vertices, indices = np.unique(_vertices(response.body), axis=0, return_inverse=True)
    faces = indices.reshape(-1, 3)
    pairs = np.stack([faces, np.roll(faces, 1, axis=1)], axis=-1).reshape(-1, 2)
    _, counts = np.unique(np.sort(pairs, axis=1), axis=0, return_counts=True)
    assert len(vertices) and np.all(counts == 2)


def test_unrepairable_mesh_does_not_download(monkeypatch):
    import backend.core.print_surface as surfaces

    monkeypatch.setattr(routes, "_print_scene", lambda asm: PrintScene("test"))
    monkeypatch.setattr(
        surfaces, "rasterize", lambda *args, **kwargs: volume(filament())
    )
    monkeypatch.setattr(
        PrintVolume,
        "surface",
        lambda self, smooth: SurfaceMesh(np.eye(3), np.array([[0, 1, 2]]), []),
    )
    with pytest.raises(HTTPException) as e:
        routes.export_surface_stl()
    assert e.value.status_code == 422
    assert "edge" in e.value.detail


def test_recorded_linker_paths_follow_bonds_and_instance_transform():
    from types import SimpleNamespace as NS
    from backend.core.print_particles import conjugation_paths

    particle = NS(
        id="gold",
        visible=True,
        diameter_nm=6,
        pose=NS(to_array=lambda: np.eye(4)),
        biotin_dna=[NS(strand_id="biotin")],
    )
    attachment = NS(
        nanoparticle_id="gold",
        attach_end="5p",
        surface_strands=[NS(strand_id="thiol", site_local=(1, 0, 0))],
    )
    inputs = NS(nanoparticles=[particle], nanoparticle_conjugations=[attachment])
    # Mock the print adapter's bond indices, including an explicitly unbound
    # biotin spacer. Its closest DNA atom must not create another support.
    atoms = [
        NS(strand_id="thiol", name=name, is_modified=True, seq_num=1)
        for name in ("SNP", "PLK", "O5'")
    ]
    atoms.extend(NS(strand_id="biotin", residue=name) for name in ("BTE", "BTE", "DA"))
    model = NS(atoms=atoms, bonds=[(0, 1), (1, 2), (3, 4)])
    xyz = np.arange(18).reshape(6, 3)
    world = np.eye(4)
    world[:3, 3] = [4, 5, 6]
    paths = conjugation_paths(inputs, model, xyz, world)
    np.testing.assert_array_equal(paths[:-1], xyz[model.bonds])
    np.testing.assert_array_equal(paths[-1], [[7, 5, 6], xyz[0]])


def tether_scene():
    # A sparse print mask with a bond spanning an otherwise empty region.
    sites = np.array([[3.0, 0, 0], [3.2, 0, 0], [4.7, 0, 0], [5.0, 0, 0]])
    return PrintScene(
        "tether",
        positions=[sites],
        radii=[np.full(len(sites), 0.16)],
        owners=["strand"] * len(sites),
        categories=["linker"] * len(sites),
        cores=[(np.zeros(3), 3.0)],
        core_categories=["gold"],
        conjugations=[np.stack((sites[:-1], sites[1:]), axis=1)],
    )


def test_linker_gets_continuous_print_material_up_to_particle():
    from backend.core.print_surface import rasterize

    v = rasterize(tether_scene(), 0.2, 0.28, 1.56)

    def inside(x, y):
        return v.grid[tuple(np.rint(([x, y, 0] - v.origin) / v.spacing).astype(int))]

    assert reinforce(v, 0, 200) == 0
    assert not inside(4, 0)
    assert reinforce(v, 1, 200) > 0
    assert all(inside(x, 0.2) for x in np.arange(3, 5, 0.1))
    assert not inside(0, 3.6)


@pytest.mark.parametrize("smooth", [0, 15])
def test_mixed_particle_is_spherical_in_stl_and_3mf(monkeypatch, smooth):
    from io import BytesIO
    from zipfile import ZipFile
    from xml.etree import ElementTree
    from backend.core.print_colors import ColorPlan

    monkeypatch.setattr(routes, "_print_scene", lambda *a, **kw: tether_scene())
    stl = routes.export_surface_stl(smooth=smooth, min_thickness_mm=1)
    plan = ColorPlan(palette=["#cb9a00", "#007799"], slots={"gold": 0, "linker": 1})
    color = routes.export_surface_3mf(
        smooth=smooth, min_thickness_mm=1, color_plan=plan.model_dump_json()
    )
    for response in (stl, color):
        assert response.headers["X-NADOC-Print"].startswith(
            "1 solid component, 0 boundary edges, 0 non-manifold edges"
        )
    with ZipFile(BytesIO(color.body)) as archive:
        xml = ElementTree.fromstring(archive.read("3D/3dmodel.model"))
    gold = next(
        obj for obj in xml.findall(".//{*}object") if "Gold" in obj.get("name", "")
    )
    points = np.array(
        [[float(v.get(k)) for k in "xyz"] for v in gold.findall(".//{*}vertex")]
    )
    assert len(points) > 100
    # Independent auto-fit scales. All vertices on the separate material
    # and the exposed hemisphere on the union must lie on a single radius.
    vertices = _vertices(stl.body)
    for shell in (points, vertices[vertices[:, 0] < 0]):
        radii = np.linalg.norm(shell, axis=1)
        assert np.ptp(radii) < 0.0001
