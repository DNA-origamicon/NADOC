"""Downloadable print surfaces for the active part or visible assembly."""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from backend.api.crud import _design_for_export, _export_filename_stem
from backend.core.models import Design
from backend.api.print_visualization import PrintVisualization, visualized_scene

router = APIRouter()


def _print_scene(assembly, *, classify=False):
    from backend.core.print_scene import PrintScene, assembly_print_scene

    if assembly:
        from backend.api import assembly_state
        from backend.api.assembly import (
            _assembly_source_path,
            _design_with_instance_overrides,
            _display_design,
        )

        document = assembly_state.get_or_404()
        path = _assembly_source_path(document)
        return assembly_print_scene(
            document,
            lambda inst: _display_design(_design_with_instance_overrides(inst, path)),
            classify=classify,
        )
    design = _design_for_export()
    scene = PrintScene(design.metadata.name or "design", classify=classify)
    scene.add_part(design, np.eye(4))
    return scene


@router.get("/design/export/3mf/options")
def print_color_options(assembly: bool = False):
    """Use actual visible atoms and placed cores, including assembly overrides."""
    from backend.core.print_colors import inventory

    try:
        return inventory(_print_scene(assembly, classify=True))
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


def _display_part(design):
    return design.model_copy(update={"strands": design.active_strands()})


@router.post("/design/export/3mf/options")
def snapshot_color_options(design: Design):
    """Use the same read-only external topology as the simulation renderer."""
    from backend.core.print_colors import inventory
    from backend.core.print_scene import PrintScene

    try:
        scene = PrintScene("view", classify=True)
        scene.add_part(_display_part(design), np.eye(4))
        return inventory(scene)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


def _color_parts(
    volume, mesh, scene, plan, staple_colors, smooth, scale, spacing, probe
):
    if plan is not None:
        if volume is None:
            parts, merged = plan.spheres(scene, spacing, probe), 0
        else:
            parts, merged = volume.planned_parts(mesh, scene, plan, smooth, scale)
        report = f"{len(parts)} filament" + ("s" if len(parts) != 1 else "")
        if plan.island_mm3:
            report += f", {merged} small regions merged"
        return parts, report
    if volume is None:
        return [(mesh, "particles", "#29B6F6")], "1 filament"
    parts, stats, k = volume.colored(mesh, scene.strands, staple_colors, smooth)
    return parts, (
        f"{k} staple colors, {stats['n_staples']} staples, "
        f"{stats['conflicts']} adjacent same-color"
    )


def _export(
    assembly,
    grid_spacing,
    probe_radius,
    target_mm,
    radius_inflate,
    smooth,
    staple_colors=None,
    min_thickness_mm=0,
    color_plan=None,
    visualization=None,
):
    from backend.core.print_repair import reinforce
    from backend.core.print_particles import isolated_particles
    from backend.core.print_surface import print_report, rasterize
    from backend.core.stl_export import auto_scale, export_stl
    from backend.core.threemf_export import export_3mf_parts

    color = staple_colors is not None
    ext = "3mf" if color else "stl"
    try:
        if not all(
            math.isfinite(x) and x > 0
            for x in (grid_spacing, target_mm, radius_inflate)
        ):
            raise ValueError(
                "Grid spacing, print size and radius multiplier must be finite and positive."
            )
        if smooth < 0 or not math.isfinite(probe_radius) or probe_radius < 0:
            raise ValueError(
                "Smoothing and probe radius must be nonnegative and finite."
            )
        if not 0 <= min_thickness_mm < target_mm:
            raise ValueError(
                "Thickness must be nonnegative and smaller than the printed size."
            )
        plan = None
        if color_plan is not None:
            from backend.core.print_colors import ColorPlan

            plan = ColorPlan.model_validate_json(color_plan)
        if visualization is not None:
            if assembly and not visualization.design:
                raise ValueError("An assembly simulation needs its display snapshot.")
            design = (
                _display_part(visualization.design)
                if visualization.design
                else _design_for_export()
            )
            scene = visualized_scene(design, visualization, plan)
        elif plan:
            scene = _print_scene(assembly, classify=True)
            plan.validate_scene(scene)
        else:
            scene = _print_scene(assembly)
        added = 0
        name = _export_filename_stem(scene.name).replace(" ", "_")
        volume = None
        mesh = isolated_particles(scene, grid_spacing, probe_radius)
        if mesh is None:
            volume = rasterize(
                scene, grid_spacing, probe_radius, 1.2 * radius_inflate, color=color
            )
            added = reinforce(volume, min_thickness_mm, target_mm)
        headers = {
            "Content-Disposition": f'attachment; filename="{name}.{ext}"',
            "Access-Control-Expose-Headers": "X-NADOC-Coloring, X-NADOC-Print, Content-Disposition",
        }
        # A tiny island may collapse at float32 precision after smoothing.
        # Retry the original closed grid without smoothing before refusing it.
        for attempt in (smooth, 0):
            if volume is not None:
                mesh = volume.surface(attempt)
            scale = auto_scale(mesh, target_mm)
            if color:
                parts, headers["X-NADOC-Coloring"] = _color_parts(
                    volume,
                    mesh,
                    scene,
                    plan,
                    staple_colors,
                    attempt,
                    scale,
                    grid_spacing,
                    probe_radius,
                )
                meshes = [p[0] for p in parts]
                # Welding and smoothing can move the final extrema slightly.
                lo = np.min([p.vertices.min(0) for p in meshes], axis=0)
                hi = np.max([p.vertices.max(0) for p in meshes], axis=0)
                scale = target_mm / float((hi - lo).max())
            else:
                meshes = [mesh]
            try:
                headers["X-NADOC-Print"] = print_report(
                    volume,
                    meshes,
                    scale,
                    len(scene.warnings),
                    isolated=scene.cores if volume is None else (),
                    width=min_thickness_mm,
                    added=added,
                )
            except ValueError:
                if not attempt or volume is None:
                    raise
                continue
            if smooth and not attempt:
                headers["X-NADOC-Print"] += ", smoothing skipped to preserve topology"
            break
        data = (
            export_3mf_parts(parts, scale=scale, name=name)
            if color
            else export_stl(mesh, scale=scale, name=name)
        )
        return Response(content=data, media_type=f"model/{ext}", headers=headers)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.get("/design/export/stl")
def export_surface_stl(
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    target_mm: float = 200.0,
    radius_inflate: float = 1.30,
    smooth: int = 15,
    assembly: bool = False,
    min_thickness_mm: float = 0.0,
) -> Response:
    """Binary STL. Distances in nm except target_mm, the longest printed dimension."""
    return _export(
        assembly,
        grid_spacing,
        probe_radius,
        target_mm,
        radius_inflate,
        smooth,
        min_thickness_mm=min_thickness_mm,
    )


@router.get("/design/export/3mf")
def export_surface_3mf(
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    target_mm: float = 200.0,
    radius_inflate: float = 1.30,
    smooth: int = 15,
    staple_colors: int = 3,
    assembly: bool = False,
    min_thickness_mm: float = 0.0,
    color_plan: str | None = None,
) -> Response:
    """Closed colour parts with optional JSON filament assignments."""
    return _export(
        assembly,
        grid_spacing,
        probe_radius,
        target_mm,
        radius_inflate,
        smooth,
        staple_colors,
        min_thickness_mm,
        color_plan,
    )


@router.post("/design/export/print/{format}/visualized")
def export_visualized_print(
    format: Literal["stl", "3mf"],
    visualization: PrintVisualization,
    grid_spacing: float = 0.20,
    probe_radius: float = 0.28,
    target_mm: float = 200.0,
    radius_inflate: float = 1.30,
    smooth: int = 15,
    assembly: bool = False,
    min_thickness_mm: float = 0.0,
    color_plan: str | None = None,
) -> Response:
    return _export(
        assembly,
        grid_spacing,
        probe_radius,
        target_mm,
        radius_inflate,
        smooth,
        3 if format == "3mf" else None,
        min_thickness_mm,
        color_plan,
        visualization,
    )
