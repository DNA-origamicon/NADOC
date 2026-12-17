"""Turn one frozen display frame into print inputs without reopening a job."""

from typing import Annotated

import numpy as np
from pydantic import BaseModel, Field, FiniteFloat

from backend.api.routes_export_structure import (
    PdbVisualizationPosition,
    PdbVisualizationColoring,
    _pdb_visualization_overrides,
    _pdb_coloring_values,
)
from backend.core.models import Design, Mat4x4
from backend.core.print_scene import PrintScene
from backend.core.protein import PROTEIN_SENTINEL_PREFIX

Matrix = Annotated[list[FiniteFloat], Field(min_length=16, max_length=16)]


Axis = tuple[FiniteFloat, FiniteFloat, FiniteFloat]


class PrintPosition(PdbVisualizationPosition):
    a1: Axis | None = None
    a3: Axis | None = None


class PrintVisualization(BaseModel):
    design_id: str | None = None
    design: Design | None = None
    positions: list[PrintPosition] = Field(min_length=1)
    coloring: PdbVisualizationColoring | None = None
    particle_poses: dict[str, Matrix] = Field(default_factory=dict)
    protein_transforms: dict[str, Matrix] = Field(default_factory=dict)


def _key(atom):
    if atom.crossover_id is not None:
        return ("__xb__", str(atom.crossover_id), atom.extra_base_k or 0)
    if atom.extension_id is not None:
        return ("__ext_" + atom.extension_id, atom.ext_k or 0)
    key = (
        atom.helix_id,
        atom.bp_index,
        getattr(atom.direction, "value", atom.direction),
    )
    return key + (atom.copy_k,) if atom.copy_k else key


def _apply_map(scene, keys, coloring, plan):
    if not plan or plan.staple_sets:
        raise ValueError("Select filaments for the simulation map.")
    count = len(plan.palette)
    bands = [f"band_{i + 1}" for i in range(count)]
    if set(plan.slots) != {*bands, "unmapped"} or max(plan.slots.values()) >= count:
        raise ValueError("Invalid simulation color assignments.")
    lo, hi = coloring.lo, coloring.hi
    values = {
        k[:2] if k[0].startswith("__ext_") else k: v
        for k, v in _pdb_coloring_values(coloring).items()
    }
    if not np.isfinite([lo, hi, *values.values()]).all() or hi < lo:
        raise ValueError("Invalid simulation color range.")
    mapped = {}
    for key, value in values.items():
        t = (value - lo) / (hi - lo) if hi - lo > 1e-9 else 0
        mapped[key] = bands[min(count - 1, int(max(0, min(1, t)) * count))]
    if not any(k in mapped for k in keys):
        raise ValueError("The map has no values for the current model.")
    scene.categories = [mapped.get(k, "unmapped") for k in keys]
    scene.categories.extend(["unmapped"] * (len(scene.owners) - len(keys)))
    scene.core_categories = ["unmapped"] * len(scene.cores)


def _oriented_model(design, positions):
    """Invert the oxDNA display-site offset before calling its CM-based renderer."""
    from backend.core.oxdna_health import build_display_model
    from backend.physics.oxdna_interface import oxdna_backbone_sites

    a1 = np.asarray([p.a1 for p in positions])
    a3 = np.asarray([p.a3 for p in positions])
    xyz = np.asarray([p.backbone_position for p in positions])
    centres = xyz - oxdna_backbone_sites(np.zeros_like(xyz), a1, a3)
    frame = {}
    for i, p in enumerate(positions):
        if p.helix_id == "__xb__":
            key = ("__xb__", str(p.bp_index), int(p.direction))
        else:
            direction = str(p.direction).upper()
            direction = {"1": "FORWARD", "+1": "FORWARD", "-1": "REVERSE"}.get(
                direction, direction
            )
            key = (str(p.helix_id), int(p.bp_index), direction)
        frame[key] = {"backbone_position": centres[i], "a1": a1[i], "a3": a3[i]}
    return build_display_model(design, frame, include_proteins=True)


def visualized_scene(design, snapshot, plan):
    from backend.core.atomistic import build_atomistic_model
    from backend.core.cg_to_atomistic import deformed_helix_axes

    if snapshot.design_id and snapshot.design_id != design.id:
        raise ValueError("The current part changed. Reopen the export dialog.")
    regular, inserts, tails = _pdb_visualization_overrides(snapshot.positions)
    if not np.isfinite([p.backbone_position for p in snapshot.positions]).all():
        raise ValueError("Invalid simulation coordinates.")
    if len(regular) + len(inserts) + len(tails) != len(snapshot.positions):
        raise ValueError("Duplicate positions in the simulation frame.")
    if snapshot.particle_poses:
        particles = [
            p.model_copy(update={"pose": Mat4x4(values=snapshot.particle_poses[p.id])})
            if p.id in snapshot.particle_poses
            else p
            for p in design.nanoparticles
        ]
        design = design.model_copy(update={"nanoparticles": particles})

    # Same deformed centerline as the visualized atomistic representation.
    # The displayed backbone coordinates already include world placement.
    frame = {k: {"backbone_position": xyz} for k, xyz in regular.items() if len(k) == 3}
    ranges = {h.id: range(h.bp_start, h.bp_start + h.length_bp) for h in design.helices}
    if any(h in ranges and bp not in ranges[h] for h, bp, _ in frame):
        raise ValueError("Simulation base positions fall outside the current helices.")
    frame = {k: v for k, v in frame.items() if k[0] in ranges}
    if all(p.a1 and p.a3 and not p.copy_index for p in snapshot.positions):
        model = _oriented_model(design, snapshot.positions)
    else:
        model = build_atomistic_model(
            design,
            nuc_pos_override=regular,
            axis_override=deformed_helix_axes(design, frame) or None,
            xb_pos_override=inserts or None,
            ext_pos_override=tails or None,
            include_proteins=True,
            close_backbone=True,
            apply_design_geometry=False,
        )
    scene = PrintScene(
        (design.metadata.name or "design") + "_view",
        classify=bool(plan and not snapshot.coloring),
    )
    scene.add_part(design, np.eye(4), model=model)
    keys = [_key(a) for a in model.atoms]
    supplied = set(regular)
    supplied.update(("__xb__", str(x), k) for x, k in inserts)
    supplied.update(("__ext_" + x, k) for x, k in tails)
    if not supplied.intersection(keys):
        raise ValueError("Simulation positions do not match the current part.")
    for i, a in enumerate(model.atoms):
        hid = a.helix_id or ""
        if hid.startswith(PROTEIN_SENTINEL_PREFIX):
            transform = snapshot.protein_transforms.get(
                hid[len(PROTEIN_SENTINEL_PREFIX) :]
            )
            if transform:
                m = np.asarray(transform).reshape(4, 4)
                scene.positions[0][i] = m[:3, :3] @ scene.positions[0][i] + m[:3, 3]
    if snapshot.coloring:
        _apply_map(scene, keys, snapshot.coloring, plan)
    elif plan:
        plan.validate_scene(scene)
    return scene
