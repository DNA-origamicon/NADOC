"""
API layer — per-instance + whole-assembly **geometry** route handlers
(extracted from assembly.py).

These six routes are read-only: they resolve a PartInstance's base Design (or
all visible instances at once) and compute its geometry — nucleotide positions,
bend centers, all-atom model, molecular surface — in the instance's local frame.
The frontend applies each instance's placement transform via its Three.js Group
matrix. They never mutate the assembly; that single read-only "derive geometry
for display" reason-to-change is what makes them a cohesive unit.

Routes
------
  GET /assembly/instances/{id}/design               — base Design (no overrides)
  GET /assembly/instances/{id}/geometry             — nucleotide geometry (overrides applied)
  GET /assembly/instances/{id}/bend-centers         — one connector per bend op
  GET /assembly/instances/{id}/atomistic-geometry   — heavy-atom all-atom model
  GET /assembly/instances/{id}/surface-geometry     — triangulated molecular surface
  GET /assembly/geometry                            — batch geometry, all visible instances (dedup by source)

Back-imports (raw-B=6, all shared read-kernel / cache infrastructure, bespoke-B=0):
``_find_instance`` (the trivial instance lookup, 7+ shared callers),
``_assembly_source_path`` / ``_load_design_from_source`` / ``_design_with_instance_overrides``
(file-IO design-load infra, L4-blocked from core, 3-7 shared callers each),
``_display_design`` (shared cross-region display shim, also used by the polymerize
router), and ``_geo_cache_key`` (api shim threading the monkeypatch-able
``_WORKSPACE_DIR`` into the pure key fn). The pure LRU ``geo_cache_get`` /
``geo_cache_set`` are imported DIRECTLY from ``backend.core.assembly_geometry``
(Refactor #49), not back from the god-file — they have no workspace dependency.
The geometry math itself (``_geometry_for_design``, ``deformed_helix_axes``,
``build_atomistic_model``, ``compute_surface``, …) is imported function-locally
from ``backend.api.crud`` / ``backend.core`` exactly as it was in assembly.py —
not back from the god-file.

URLs are unchanged from their previous home in assembly.py. Mounting is done in
``backend/api/main.py`` via ``app.include_router(...)``.
"""

from __future__ import annotations

from typing import Literal

from backend.core.display_placement import measured_display_placement
from backend.core.native_compact_geometry import native_compact_geometry

from fastapi import APIRouter, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.api import assembly_state
from backend.api.native_geometry_response import native_geometry_response
from backend.api.routes_display_geometry import SurfaceRegionRequest, build_region_surface
from backend.api.assembly import (
    _assembly_source_path,
    _design_with_instance_overrides,
    _display_design,
    _find_instance,
    _geo_cache_key,
    _load_design_from_source,
)
from backend.core.assembly_geometry import (
    geo_cache_get as _geo_cache_get,
    display_geo_cache_key,
    cache_display_geometry,
)

router = APIRouter()


@router.get("/assembly/instances/{instance_id}/design", status_code=200)
def get_instance_design(instance_id: str) -> dict:
    """Resolve and return the base Design for a PartInstance (without cluster_transform_overrides).

    Used by the part-context editor and cluster panel — they need the source design as
    authored, not the assembly-level override positions.  For geometry rendering use the
    /geometry endpoint which applies overrides and includes "design" in the response.
    """
    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _load_design_from_source(inst.source, _assembly_source_path(assembly))
    return {"design": design.to_dict(), "instance_name": inst.name, "assembly_id": assembly.id}


@router.get("/assembly/instances/{instance_id}/history-support")
def get_instance_history_support(instance_id: str) -> dict:
    from backend.api.part_history_support import history_support
    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _load_design_from_source(inst.source, _assembly_source_path(assembly))
    return history_support(design)


@router.get("/assembly/instances/{instance_id}/geometry", status_code=200)
def get_instance_geometry(
    instance_id: str,
    measured_positioning: bool = Query(True),
    wire_format: Literal["json", "ndgb1"] = Query("json", alias="format"),
) -> Response:
    """
    Compute and return nucleotide geometry for a PartInstance's Design.

    Geometry is returned in the instance's local frame (transform NOT applied).
    The frontend applies the Mat4x4 transform to the Three.js Group matrix.
    Uses the same _geometry_for_design / deformed_helix_axes functions as the
    main design geometry endpoint.

    Response shape: ``{ nucleotides_compact, helix_axes, design }``. The
    compact wire format is ~50% smaller than the dict-per-nuc form and
    parses ~50% faster in the browser — substantial when a single instance
    is a 60k-bp origami.

    Response includes "design" (with cluster_transform_overrides applied) so
    callers do not need a separate /design request.
    """
    measured_positioning = measured_display_placement(measured_positioning)
    from backend.api.crud import (
        _geometry_for_design,
        _inject_joint_world_axes,
    )
    from backend.core.deformation import (
        deformed_helix_axes,
        _apply_ovhg_rotations_to_axes,
    )

    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)

    base_key = _geo_cache_key(inst)
    key = display_geo_cache_key(base_key)
    cached = _geo_cache_get(key) if key else None
    if cached:
        return native_geometry_response(cached, wire_format)

    design = _display_design(_design_with_instance_overrides(inst))
    compact = native_compact_geometry(design, reuse_arrays=True) if wire_format == "ndgb1" else None
    nucleotides = [] if compact is not None else _geometry_for_design(
        design,
        measured_positioning=measured_positioning,
        junction_balance=True,
    )
    axes = deformed_helix_axes(design)
    if compact is None:
        _apply_ovhg_rotations_to_axes(design, axes, nucleotides)
    design_dict = design.to_dict()
    from backend.core.cpd_representation import inject_cpd_representation
    inject_cpd_representation(design_dict)
    # Derive world-space cluster-joint axes (axis_origin / axis_direction) from the
    # local-frame storage, same as the design-view GET. Without this the assembly
    # part-joint drag reads undefined joint.axis_origin and throws.
    _inject_joint_world_axes(design_dict)
    return native_geometry_response(cache_display_geometry(key, nucleotides, axes, design_dict, compact=compact), wire_format)


@router.get("/assembly/instances/{instance_id}/bend-centers", status_code=200)
def get_instance_bend_centers(instance_id: str) -> dict:
    """
    Return one connector per bend op for this part instance, at the bend's
    center of curvature with its normal along the bend axis.

    Used by the assembly editor's Define-Mate flow to expose bend centers as
    pickable connectors (CAD-style "mate two arcs by their circle centers").

    Geometry is in the instance's local frame — frontend applies the instance
    placement transform exactly like for blunt-end connectors.

    Response: ``{ bend_centers: [{label, position, normal, cluster_id, bend_index, radius_nm}] }``
    """
    from backend.core.deformation import compute_bend_centers

    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _display_design(
        _design_with_instance_overrides(inst, _assembly_source_path(assembly))
    )
    return {"bend_centers": compute_bend_centers(design)}


@router.get("/assembly/instances/{instance_id}/atomistic-geometry", status_code=200)
def get_instance_atomistic_geometry(instance_id: str) -> dict:
    """
    Compute and return the heavy-atom all-atom model for a PartInstance's design.

    Geometry is returned in the instance's local frame — same convention as
    /assembly/instances/{id}/geometry.  The frontend applies the instance
    placement transform via the Three.js Group matrix.

    Response: { atoms: [...], bonds: [[i,j], ...], element_meta: {...} }
    Same schema as GET /api/design/atomistic.
    """
    from backend.core.atomistic import build_atomistic_model, atomistic_to_json

    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _display_design(_design_with_instance_overrides(inst, _assembly_source_path(assembly)))
    return atomistic_to_json(build_atomistic_model(design, include_proteins=True, strand_loop_display=True))


@router.get("/assembly/instances/{instance_id}/protein-geometry", status_code=200)
def get_instance_protein_geometry(instance_id: str) -> dict:
    """Return only placed protein atoms for a part's lightweight Full trace."""
    from backend.core.atomistic import AtomisticModel, atomistic_to_json
    from backend.core.protein import build_protein_attachment_atoms

    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _display_design(_design_with_instance_overrides(inst, _assembly_source_path(assembly)))
    atoms, bonds, _ = build_protein_attachment_atoms(design)
    return atomistic_to_json(AtomisticModel(atoms=atoms, bonds=bonds))


@router.get("/assembly/instances/{instance_id}/surface-geometry", status_code=200)
def get_instance_surface_geometry(
    instance_id: str,
    color_mode: str = "strand",
    grid_spacing: float = 0.20,
    probe_radius: float = 0.06,
    radius_inflate: float = 1.30,
    smooth: int = 15,
    detail: str = "coarse",
) -> dict:
    """
    Compute and return a triangulated molecular surface for a PartInstance's design.

    Geometry is returned in the instance's local frame — same convention as
    /assembly/instances/{id}/atomistic-geometry; the frontend instances the mesh
    at each placement transform.  Defaults match GET /api/design/surface
    (radius_inflate=1.30, smooth=15) so the visual matches the design view and
    the STL export.

    Response: { vertices, faces, vertex_colors, stats } — same schema as
    GET /api/design/surface.
    """
    import time
    from backend.api.routes_display_geometry import _build_design_surface_mesh
    from backend.core.surface import surface_to_json

    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _display_design(_design_with_instance_overrides(inst, _assembly_source_path(assembly)))
    t0 = time.perf_counter()
    mesh = _build_design_surface_mesh(
        design, grid_spacing, probe_radius, radius_inflate, smooth, detail
    )
    t_ms = (time.perf_counter() - t0) * 1000.0
    return surface_to_json(mesh, design, color_mode=color_mode, t_ms=t_ms)


@router.get("/assembly/geometry", status_code=200)
def get_assembly_geometry(
    measured_positioning: bool = Query(True),
    wire_format: Literal["json", "ndgb1"] = Query("json", alias="format"),
) -> Response:
    """Display geometry for all visible instances, deduplicated by source."""
    return _assembly_geometry(measured_positioning, wire_format)


class AssemblyGeometrySelection(BaseModel):
    instance_ids: list[str] = Field(min_length=1, max_length=4096)


@router.post("/assembly/geometry", status_code=200)
def get_selected_assembly_geometry(
    body: AssemblyGeometrySelection,
    wire_format: Literal["json", "ndgb1"] = Query("json", alias="format"),
) -> Response:
    """Read-only display query for selected source representatives, including hidden ones."""
    return _assembly_geometry(True, wire_format, set(body.instance_ids))


def _assembly_geometry(measured_positioning, wire_format, instance_ids=None) -> Response:
    """
    Batch geometry for selected instances, or all visible instances if omitted.

    **Response shape (Phase-3 dedup):**
    ```
    {
      "sources":   { "<srcKey>": { "nucleotides_compact": {...}, "helix_axes": [...], "design": {...} } },
      "instances": { "<instId>": "<srcKey>", ... },
      "errors":    { "<instId>": "<message>", ... }   # only for instances that failed
    }
    ```

    Two N-clone instances of the same part share **one** source entry.
    The compact wire format is ~50% smaller than the per-nuc dict form
    and parses proportionally faster.

    Invisible instances are omitted only for the unselected GET. The per-instance route
    ``/assembly/instances/{id}/geometry`` is unchanged in shape (it returns
    one ``nucleotides_compact`` directly).
    """
    measured_positioning = measured_display_placement(measured_positioning)
    from backend.api.crud import (
        _geometry_for_design,
        _inject_joint_world_axes,
    )
    from backend.core.deformation import (
        deformed_helix_axes,
        _apply_ovhg_rotations_to_axes,
    )

    assembly = assembly_state.get_or_404()
    sources: dict[str, dict] = {}
    instance_to_src: dict[str, str] = {}
    errors: dict[str, str] = {}
    if instance_ids is not None:
        known = {inst.id for inst in assembly.instances}
        errors.update({iid: "Instance not found" for iid in sorted(instance_ids - known)})

    def _source_key_for(inst) -> str:
        # Reuse the geometry-cache key (file path + mtime suffix, or
        # inline-design id, plus cluster-transform overrides hash) so two
        # instances of the same part with no overrides share one source.
        base = _geo_cache_key(inst) or f"inst:{inst.id}"
        return display_geo_cache_key(base)

    for inst in assembly.instances:
        if (inst.id not in instance_ids if instance_ids is not None else not inst.visible):
            continue
        try:
            src_key = _source_key_for(inst)
            instance_to_src[inst.id] = src_key
            if src_key in sources:
                continue  # already computed for an earlier identical-source instance

            base_key = _geo_cache_key(inst)
            key = display_geo_cache_key(base_key)
            cached = _geo_cache_get(key) if key else None
            if cached:
                sources[src_key] = cached
                continue

            design = _display_design(_design_with_instance_overrides(inst))
            compact = native_compact_geometry(design, reuse_arrays=True) if wire_format == "ndgb1" else None
            nucleotides = [] if compact is not None else _geometry_for_design(
                design,
                measured_positioning=measured_positioning,
                junction_balance=True,
            )
            axes = deformed_helix_axes(design)
            if compact is None:
                _apply_ovhg_rotations_to_axes(design, axes, nucleotides)
            design_dict = design.to_dict()
            from backend.core.cpd_representation import inject_cpd_representation
            inject_cpd_representation(design_dict)
            _inject_joint_world_axes(design_dict)
            sources[src_key] = cache_display_geometry(key, nucleotides, axes, design_dict, compact=compact)
        except Exception as exc:
            errors[inst.id] = str(exc)
    return native_geometry_response({"sources": sources, "instances": instance_to_src, "errors": errors}, wire_format)


@router.post("/assembly/instances/{instance_id}/surface/region")
def get_instance_region_surface(instance_id: str, body: SurfaceRegionRequest) -> dict:
    assembly = assembly_state.get_or_404()
    inst = _find_instance(assembly, instance_id)
    design = _display_design(_design_with_instance_overrides(inst, _assembly_source_path(assembly)))
    return build_region_surface(design, body)
