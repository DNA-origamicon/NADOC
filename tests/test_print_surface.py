"""End-to-end print downloads from read-only files plus rasterizer unit checks."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace as NS
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import routes_export_3dprint as routes
from backend.core import print_scene
from backend.core.models import Assembly, Design
from backend.core.print_scene import PrintScene, assembly_print_scene
from backend.core.print_surface import rasterize, print_report

ROOT = Path(__file__).resolve().parents[1]


def _vertices(body):
    count = int.from_bytes(body[80:84], "little")
    assert len(body) == 84 + 50 * count
    return np.ndarray((count, 3, 3), "<f4", body, 96, (50, 12, 4)).reshape(-1, 3)


@pytest.mark.parametrize("color", [False, True])
def test_particle_only_download(monkeypatch, color):
    path = ROOT / "tests/fixtures/connectivity/NP_gen_tests.nadoc"
    design = Design.from_json(path.read_text())
    monkeypatch.setattr(routes, "_design_for_export", lambda: design)
    export = routes.export_surface_3mf if color else routes.export_surface_stl
    response = export(grid_spacing=0.3, target_mm=120, smooth=0)
    assert response.headers["X-NADOC-Print"].startswith("4 solid component")
    assert "0 boundary edges" in response.headers["X-NADOC-Print"]
    if color:
        with ZipFile(BytesIO(response.body)) as z:
            xml = ElementTree.fromstring(z.read("3D/3dmodel.model"))
            vertices = np.array(
                [[float(v.get(k)) for k in "xyz"] for v in xml.findall(".//{*}vertex")]
            )
    else:
        vertices = _vertices(response.body)
    assert np.ptp(vertices, axis=0).max() == pytest.approx(120, abs=0.001)
    centers = np.array([p.pose.to_array()[:3, 3] for p in design.nanoparticles])
    scale = 120 / (np.ptp(centers, axis=0).max() + 10)
    for c in centers:
        assert np.min(np.linalg.norm(vertices / scale - c, axis=1)) == pytest.approx(
            5, abs=0.5
        )


def test_extra_bases_reach_print_grid(monkeypatch):
    design = Design.from_json(
        (ROOT / "Examples/2hb_xover_atoms_test.nadoc").read_text()
    )
    monkeypatch.setattr(routes, "_design_for_export", lambda: design)
    build = print_scene.build_atomistic_model
    seen = {}

    def capture(d, **kwargs):
        assert kwargs["include_proteins"] and kwargs["strand_loop_display"]
        model = build(d, **kwargs)
        for i, a in enumerate(model.atoms):
            if a.crossover_id:
                seen[a.crossover_id, a.extra_base_k] = (i, (a.x, a.y, a.z))
        return model

    monkeypatch.setattr(print_scene, "build_atomistic_model", capture)
    scene = routes._print_scene(False)
    assert set(seen) == {
        (x.id, k) for x in design.crossovers for k in range(len(x.extra_bases))
    }
    volume = rasterize(scene, 0.2, 0.28, 1.56)
    for i, pos in seen.values():
        np.testing.assert_allclose(scene.positions[0][i], pos)
        assert volume.grid[tuple(np.rint((pos - volume.origin) / 0.2).astype(int))]


def test_instance_world_transforms_preserve_strand_identity():
    guide = ROOT / "docs/guides/polymerization"
    assembly = Assembly.from_json(
        (guide / "__e2e__6hb-linear-polymer.nass").read_text()
    )
    design = Design.from_json((guide / "__e2e__6hb-straight.nadoc").read_text())
    scene = assembly_print_scene(assembly, lambda inst: design, classify=True)
    assert len(scene.categories) == len(scene.owners)
    assert {"scaffold", "staple"}.issubset(scene.categories)
    assert len(scene.positions) == len(assembly.instances) > 1
    assert len(scene.strands) == len(design.strands) * len(assembly.instances)
    local = []
    for inst, xyz in zip(assembly.instances, scene.positions):
        m = inst.transform.to_array()
        local.append((xyz - m[:3, 3]) @ m[:3, :3])
    np.testing.assert_allclose(local[0], local[-1], atol=1e-6)


def test_coating_and_quantum_dot_placement(monkeypatch):
    # Mock the atom stream and placement records, without authoring a part.
    atom = NS(x=0.0, y=0.0, z=0.0, strand_id="protein", element="C")
    monkeypatch.setattr(
        print_scene,
        "build_atomistic_model",
        lambda *a, **kw: NS(atoms=[atom], warnings=[]),
    )

    def pose(x):
        m = np.eye(4)
        m[0, 3] = x
        return NS(to_array=lambda: m)

    coat = NS(protein=NS(atoms=[atom]), poses=[pose(3)])
    dot = NS(
        kind="quantum_dot", visible=True, pose=pose(5), diameter_nm=4, coating=coat
    )
    inputs = NS(
        strands=[],
        protein_assets=[],
        protein_attachments=[],
        nanoparticles=[dot, NS(visible=False)],
    )
    scene = PrintScene("print")
    scene.add_part(inputs, pose(10).to_array())
    assert len(scene.cores) == 1
    np.testing.assert_allclose(np.concatenate(scene.positions)[:, 0], [10, 18])
    volume = rasterize(scene, 0.2, 0.28, 1.56)
    assert volume.grid[tuple(np.rint(([15, 0, 0] - volume.origin) / 0.2).astype(int))]
    assert "3 solid component" in print_report(volume, [volume.surface(0)], 1, 0)


def test_empty_and_invalid_export(monkeypatch):
    monkeypatch.setattr(routes, "_print_scene", lambda assembly: PrintScene("empty"))
    for export in (routes.export_surface_stl, routes.export_surface_3mf):
        for options in ({}, {"grid_spacing": 0}, {"target_mm": float("nan")}):
            with pytest.raises(HTTPException) as error:
                export(**options)
            assert error.value.status_code == 422


def test_recorded_loop_and_imported_protein(monkeypatch):
    from backend.api import doc_context, state
    from backend.api.part_protein_import_recording import capture_import, prepare_import
    from tests.test_protein import _SYNTH_PDB
    from tests.test_strand_loop_atoms import loop_design

    token = doc_context.set_current_doc("__e2e__print_loop_protein")
    try:
        source, strand_id, _ = loop_design(length=6)
        state.load_design(source)
        capture, reason = capture_import(
            _SYNTH_PDB,
            "print protein",
            False,
            "print-test",
            None,
            publish_library=False,
        )
        assert capture, reason
        design = prepare_import(capture).candidate
        assert [row.op_kind for row in design.feature_log[-2:]] == [
            "protein-import",
            "protein-attach",
        ]
        monkeypatch.setattr(routes, "_design_for_export", lambda: design)
        scene = routes._print_scene(False, classify=True)
        assert {"loop", "protein"}.issubset(scene.categories)
        assert sum(s.startswith("__protein__") for s in scene.owners) == len(
            design.protein_assets[0].atoms
        )
        assert scene.owners.count(strand_id) > 21 * 21
        assert len(_vertices(routes.export_surface_stl().body))
        assert routes.export_surface_3mf().body.startswith(b"PK")
    finally:
        state.drop_doc(doc_context.get_current_doc())
        doc_context.reset_current_doc(token)


def test_large_isolated_sphere_and_overlapping_union(monkeypatch):
    scene = PrintScene("particle", cores=[(np.zeros(3), 500.0)])
    monkeypatch.setattr(routes, "_print_scene", lambda assembly: scene)
    response = routes.export_surface_stl()
    assert "direct spheres" in response.headers["X-NADOC-Print"]
    triangles = _vertices(response.body).reshape(-1, 3, 3)
    a, b, c = triangles.transpose(1, 0, 2)
    assert np.all(np.einsum("ij,ij->i", a, np.cross(b - a, c - a)) > 0)
    np.testing.assert_allclose(np.ptp(triangles, axis=(0, 1)), 200, atol=0.001)
    scene.cores = [(np.zeros(3), 2.0), (np.array([2.0, 0.0, 0.0]), 2.0)]
    response = routes.export_surface_stl(smooth=0)
    report = response.headers["X-NADOC-Print"]
    assert report.startswith("1 solid component, 0 boundary edges")
    assert "direct spheres" not in report
    points = _vertices(response.body) * 6 / 200
    assert np.all(np.linalg.norm(points - np.array([1, 0, 0]), axis=1) > 1)


def test_thin_feature_heuristic():
    from backend.core.print_surface import _thin_features

    grid = np.zeros((110, 20, 20), bool)
    grid[4:105, 4:16, 4:16] = True
    assert _thin_features(grid, 2) == "none detected"
    grid[96, 1:6, 10] = True
    assert _thin_features(grid, 2) == "possible"
