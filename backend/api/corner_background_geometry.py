"""Fast canonical base-level display, optionally with exact derived seam poses."""


def geometry(design, model=None, *, native_corners=False, defer_extensions=False):
    from backend.core.design_geometry import (
        _geometry_for_design,
        _positions_by_helix,
        _apply_ovhg_rotations_to_axes,
    )
    from backend.core.deformation import deformed_helix_axes
    from backend.core.corner_seam_projection import _project_model
    from backend.core.corner_seam_placement import corner_insert_links

    records = _geometry_for_design(design, _corner_seams=native_corners,
                                  extension_slabs=not defer_extensions)
    if model is not None:
        links = corner_insert_links(design)
        endpoints, inserts = _project_model(model, links)
        sites = {
            (n["helix_id"], n["bp_index"], n["direction"]): n
            for n in records
            if not n.get("copy_k")
        }
        for link in links:
            for end in ("three_prime", "five_prime"):
                key = (
                    getattr(link, end + "_helix_id"),
                    getattr(link, end + "_bp"),
                    getattr(link, end + "_direction").value,
                )
                if key in sites and key in endpoints:
                    sites[key]["corner_native_backbone"] = sites[key][
                        "backbone_position"
                    ]
                    sites[key]["backbone_position"] = endpoints[key]
                    sites[key]["placement_source"] = "corner-seam-o5-v1"
                    sites[key].setdefault("corner_inserts", {})[link.id] = inserts[
                        link.id
                    ]
    axes = deformed_helix_axes(design)
    _apply_ovhg_rotations_to_axes(design, axes, records)
    straight = design.model_copy(update={"deformations": [], "cluster_transforms": []})
    straight_records = _geometry_for_design(straight, _corner_seams=False,
                                           extension_slabs=not defer_extensions)
    straight_axes = deformed_helix_axes(straight)
    _apply_ovhg_rotations_to_axes(straight, straight_axes, straight_records)
    return {
        "nucleotides": records,
        "helix_axes": axes,
        "straight_positions_by_helix": _positions_by_helix(straight_records),
        "straight_helix_axes": straight_axes,
    }
