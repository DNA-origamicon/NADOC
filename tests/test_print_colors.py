"""3MF assignment, cleanup and serialized material checks without editing documents."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace as NS
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pytest
from fastapi import HTTPException

from backend.api import routes_export_3dprint as routes
from backend.core.models import Design
from backend.core.print_colors import ColorPlan, atom_categories, simplify_islands
from backend.core.print_scene import PrintScene
from backend.core.print_surface import rasterize
from backend.core.print_repair import reinforce

ROOT = Path(__file__).resolve().parents[1]
PALETTE = ["#554433", "#1122aa", "#345abc", "#cc0099"]


def materials(response):
    assert "0 non-manifold edges" in response.headers["X-NADOC-Print"]
    with ZipFile(BytesIO(response.body)) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    bases = root.findall(".//{*}base")
    objects = [o for o in root.findall(".//{*}object") if o.find("{*}mesh") is not None]
    assert len(objects) == len(bases)
    for i, obj in enumerate(objects):
        assert int(obj.get("pindex")) == i
        assert obj.get("name") == bases[i].get("name")
        assert obj.find(".//{*}triangle") is not None
    return {b.get("name"): b.get("displaycolor") for b in bases}


def test_3mf_crossover_palette_and_merged_slots(monkeypatch):
    d = Design.from_json((ROOT / "Examples/2hb_xover_atoms_test.nadoc").read_text())
    monkeypatch.setattr(routes, "_design_for_export", lambda: d)
    assert routes.print_color_options()["categories"] == [
        "scaffold",
        "staple",
        "insert",
    ]
    plan = ColorPlan(palette=PALETTE, slots={"scaffold": 0, "staple": 0, "insert": 2})
    data = routes.export_surface_3mf(color_plan=plan.model_dump_json())
    assert materials(data) == {
        "Filament 1 - Scaffold / Staples": "#554433FF",
        "Filament 3 - Extra crossover bases": "#345ABCFF",
    }
    plan.slots.pop("insert")
    with pytest.raises(HTTPException) as err:
        routes.export_surface_3mf(color_plan=plan.model_dump_json())
    assert err.value.status_code == 422


def test_structural_map_remains_available(monkeypatch):
    d = Design.from_json((ROOT / "Examples/2hb_xover_atoms_test.nadoc").read_text())
    monkeypatch.setattr(routes, "_design_for_export", lambda: d)
    plan = ColorPlan(palette=PALETTE, slots={"scaffold": 1, "set_a": 0}, staple_sets=1)
    assert materials(routes.export_surface_3mf(color_plan=plan.model_dump_json())) == {
        "Filament 1 - Staples A": "#554433FF",
        "Filament 2 - Scaffold": "#1122AAFF",
    }


def test_isolated_particles_can_use_distinct_slots(monkeypatch):
    scene = PrintScene(
        "cores",
        cores=[(np.zeros(3), 3.0), (np.array([15.0, 0.0, 0.0]), 3.0)],
        core_categories=["dot", "gold"],
    )
    monkeypatch.setattr(routes, "_print_scene", lambda *a, **kw: scene)
    plan = ColorPlan(palette=PALETTE, slots={"gold": 2, "dot": 3})
    result = routes.export_surface_3mf(color_plan=plan.model_dump_json())
    assert materials(result) == {
        "Filament 3 - Gold nanoparticles": "#345ABCFF",
        "Filament 4 - Quantum dots": "#CC0099FF",
    }


def test_chemical_linkers_and_overhangs_have_separate_identity():
    d = NS(
        helices=[],
        strands=[
            NS(
                id="s",
                is_scaffold=False,
                loops=[],
                domains=[
                    NS(
                        helix_id="h",
                        direction="FORWARD",
                        overhang_id="o",
                        start_bp=1,
                        end_bp=1,
                    )
                ],
            )
        ],
    )

    def atom(**kw):
        return NS(
            **(
                dict(
                    strand_id="s",
                    helix_id="h",
                    direction="FORWARD",
                    bp_index=1,
                    residue="DA",
                    is_modified=False,
                    crossover_id=None,
                    extension_id=None,
                    copy_k=0,
                )
                | kw
            )
        )

    assert list(
        atom_categories(
            d,
            [
                atom(),
                atom(is_modified=True, name="SNP"),
                atom(residue="BTE"),
                atom(strand_id="__protein__abc"),
                atom(extension_id="tail"),
            ],
        )
    ) == ["overhang", "linker", "linker", "protein", "extension"]


def test_reinforced_linker_follows_nearest_chemistry_and_core_is_protected():
    points = np.array([[x, 0, 0] for x in np.arange(2.0, 10.0, 0.1)])
    scene = PrintScene(
        "mask",
        cores=[(np.zeros(3), 2.0)],
        core_categories=["gold"],
        positions=[points],
        radii=[np.full(len(points), 0.16)],
        owners=["strand"] * len(points),
        categories=["linker"] * len(points),
    )
    plan = ColorPlan(palette=PALETTE, slots={"linker": 1, "gold": 2})
    volume = rasterize(scene, 0.2, 0.28, 1.56, color=True)
    assert reinforce(volume, 1.5, 12) > 0
    labels = volume.material_labels(plan.assignments(scene, None), [2])

    def at(x, y):
        return labels[
            tuple(np.rint(([x, y, 0] - volume.origin) / volume.spacing).astype(int))
        ]

    assert at(0, 0) == 2
    assert at(5, 0.6) == 1
    assert np.array_equal(labels >= 0, volume.grid)


def test_small_region_cleanup_uses_face_area_and_keeps_detached_piece():
    labels = np.full((9, 9, 9), -1, dtype=np.int8)
    labels[1:6, 1:6, 1:6] = 0
    labels[4:6, 1:6, 1:6] = 1
    labels[3, 3, 3] = 2
    labels[7, 7, 7] = 2
    occupied = labels >= 0
    assert simplify_islands(labels, [0, 1, 2], 2) == 1
    assert labels[3, 3, 3] == 0 and labels[7, 7, 7] == 2
    assert np.array_equal(occupied, labels >= 0)


def test_displayed_frame_and_flex_map(monkeypatch):
    from backend.api.print_visualization import PrintVisualization, visualized_scene
    from backend.core.design_geometry import _geometry_for_design

    design = Design.from_json(
        (ROOT / "Examples/2hb_xover_atoms_test.nadoc").read_text()
    )
    monkeypatch.setattr(routes, "_design_for_export", lambda: design)
    before = design.model_dump_json()
    positions = _geometry_for_design(design)
    view = PrintVisualization(positions=positions)
    scene = visualized_scene(design, view, None)
    assert scene.positions[0].shape[0] > len(positions)
    stl = routes.export_visualized_print("stl", view)
    assert "0 non-manifold edges" in stl.headers["X-NADOC-Print"]
    assert "_view.stl" in stl.headers["Content-Disposition"]
    values = [
        dict(p, value=-1 if p["direction"] == "FORWARD" else 3) for p in positions
    ]
    view = PrintVisualization(
        positions=positions, coloring=dict(lo=0, hi=2, values=values)
    )
    plan = ColorPlan(
        palette=PALETTE[:2], slots={"band_1": 0, "band_2": 1, "unmapped": 0}
    )
    response = routes.export_visualized_print(
        "3mf", view, color_plan=plan.model_dump_json()
    )
    assert set(materials(response).values()) == {"#554433FF", "#1122AAFF"}
    assert routes.snapshot_color_options(design)["categories"] == [
        "scaffold",
        "staple",
        "insert",
    ]
    external = view.model_copy(update={"design": design, "design_id": design.id})
    data = routes.export_visualized_print(
        "3mf", external, assembly=True, color_plan=plan.model_dump_json()
    )
    assert materials(data) == materials(response)
    assert before == design.model_dump_json()
    with pytest.raises(HTTPException, match="do not match"):
        routes.export_visualized_print(
            "stl",
            PrintVisualization(positions=[dict(positions[0], helix_id="missing")]),
        )


def test_oriented_print_round_trips_display_sites(monkeypatch):
    from backend.api.print_visualization import PrintVisualization, _oriented_model
    from backend.core import oxdna_health
    from backend.physics.oxdna_interface import oxdna_backbone_site

    captured = {}

    def capture(design, frame, include_proteins):
        assert include_proteins
        captured.update(frame)

    monkeypatch.setattr(oxdna_health, "build_display_model", capture)
    site = [2.5, 3.5, 1.5]
    view = PrintVisualization(
        positions=[
            dict(
                helix_id="__xb__",
                bp_index="insert",
                direction=1,
                backbone_position=site,
                a1=[1, 0, 0],
                a3=[0, 0, 1],
            ),
        ]
    )
    _oriented_model(None, view.positions)
    record = captured["__xb__", "insert", 1]
    np.testing.assert_allclose(
        oxdna_backbone_site(record["backbone_position"], record["a1"], record["a3"]),
        site,
    )
