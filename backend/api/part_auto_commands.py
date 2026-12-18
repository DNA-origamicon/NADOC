"""Native routing pipeline adapters; no live sessions or stored result data."""

SCAFFOLD_KINDS = frozenset(
    {
        "auto-scaffold-seamed",
        "auto-scaffold-matched",
        "auto-scaffold-seamless",
        "route-for-polymerization",
    }
)
KINDS = SCAFFOLD_KINDS | {
    "auto-break",
    "auto-merge",
    "auto-crossover",
    "full-autostaple",
}


def scaffold(kind, design, *, history_seed=None, inherit_scaffold_end_deformations=0, corner_routing=0, corner_connection_ids=None, revolute_periodic=0, revolute_only=False, join_geometry_validation=0, join_corner_preservation=0, connection_routing=0):
    from backend.core.routing_identity import identity_scope

    from backend.core.corner_scaffold_policy import corner_routing_version

    if type(join_geometry_validation) is not int or join_geometry_validation not in (0, 1):
        raise ValueError('Unsupported Join scaffold geometry-validation version')
    if type(join_corner_preservation) is not int or join_corner_preservation not in (0, 1):
        raise ValueError('Unsupported Join corner-preservation version')
    if join_corner_preservation and (not join_geometry_validation or kind not in {
            'auto-scaffold-seamed', 'auto-scaffold-seamless'}):
        raise ValueError('Corner preservation requires guarded Seamed or Seamless routing')
    if join_corner_preservation:
        if design.feature_log_cursor != -1 or design.feature_log_sub_cursor is not None:
            raise ValueError('Return to the latest feature before routing this HC Join.')
        from backend.api.part_scaffold_join_geometry import honeycomb_join_groups
        if honeycomb_join_groups(design) is None:
            raise ValueError('Corner preservation requires the recorded HC Join construction')
    if corner_routing in (1, 2, 3, 4, 5, 6, 7) and corner_connection_ids is not None:
        if not set(corner_connection_ids) <= {link.id for link in design.forced_ligations}:
            raise ValueError("Recorded corner connections are missing from the routing input")
    from backend.core.scaffold_connections import connection_routing_version
    with identity_scope(history_seed), connection_routing_version(connection_routing), corner_routing_version(
            7 if connection_routing else corner_routing, corner_connection_ids):
        if revolute_periodic not in (0, 1):
            raise ValueError('Unsupported Revolute scaffold-span version')
        updated, result = _scaffold(kind, design, revolute_only=revolute_only)
        if inherit_scaffold_end_deformations == 1:
            from backend.core.routing_deformation_scope import inherit_scaffold_ends
            updated = inherit_scaffold_ends(design, updated)
        elif inherit_scaffold_end_deformations != 0:
            raise ValueError("Unsupported scaffold deformation inheritance version")
        if revolute_periodic == 1:
            from backend.core.revolute_scaffold import bind_scaffold_caps
            updated, adjustments = bind_scaffold_caps(design, updated, kind)
            result.revolute_adjustments = adjustments
            for item in adjustments:
                result.warnings.append(
                    f"Full Revolute: {item['repeat_span_bp']} bp repeat; radius "
                    f"{item['previous_radius_nm']:.3f} → {item['realized_radius_nm']:.3f} nm.")
        if join_geometry_validation:
            from backend.api.part_scaffold_join_geometry import check_routed_join
            if join_corner_preservation:
                from backend.core.scaffold_corner_preservation import pending_source
                with pending_source(design, updated):
                    check_routed_join(design, updated)
            else:
                check_routed_join(design, updated)
        return updated, result


def _scaffold(kind, design, *, revolute_only=False):
    from backend.core.seamed_router import auto_scaffold_seamed, auto_scaffold_matched
    from backend.core.seamless_router import auto_scaffold_seamless
    from backend.core.polymer_router import route_for_polymerization
    from backend.core.cluster_join_constraints import realize_join_constraints

    runner = {
        "auto-scaffold-seamed": auto_scaffold_seamed,
        "auto-scaffold-matched": auto_scaffold_matched,
        "auto-scaffold-seamless": auto_scaffold_seamless,
        "route-for-polymerization": route_for_polymerization,
    }[kind]
    updated, result = runner(design, revolute_only=True) if kind == "route-for-polymerization" and revolute_only else runner(design)
    if hasattr(result, "valid") and not result.valid:
        raise ValueError("; ".join(result.errors))
    pending_count = len(updated.cluster_join_constraints)
    updated = realize_join_constraints(updated)
    if pending_count and hasattr(result, "warnings"):
        result.warnings.append(
            f"Realized all {pending_count} saved Join connections; {len(updated.scaffolds())} linear scaffold paths remain."
        )
    if kind.startswith("auto-scaffold"):
        updated = updated.copy_with(
            strands=[
                s.model_copy(update={"routing_seed": []})
                if s.is_scaffold and not s.is_reference
                else s
                for s in updated.strands
            ]
        )
    return updated, result


def crossovers(design, *, history_seed=None, frame_scoped=True):
    from backend.core.routing_identity import identity_scope

    with identity_scope(history_seed):
        return _crossovers(design, frame_scoped=frame_scoped)


def _crossovers(design, *, frame_scoped=True):
    from backend.api.crud import _place_auto_crossovers

    total = sites = 0
    for _ in range(12):
        design, stats = _place_auto_crossovers(design, frame_scoped=frame_scoped)
        sites = sites or stats["sites_considered"]
        total += stats["placed"]
        if stats["placed"] == 0:
            break
    return design, {"sites_considered": sites, "placed": total}


def build(kind, design, params):
    if kind in SCAFFOLD_KINDS:
        updated, _ = scaffold(
            kind, design, history_seed=params.get("history_seed"),
            inherit_scaffold_end_deformations=params.get("inherit_scaffold_end_deformations", 0),
            corner_routing=params.get("corner_routing", 0),
            connection_routing=params.get("connection_routing", 0),
            corner_connection_ids=params.get("corner_connection_ids"),
            revolute_periodic=params.get("revolute_periodic", 0),
            revolute_only=params.get("revolute_only", False),
            join_geometry_validation=params.get("join_geometry_validation", 0),
            join_corner_preservation=params.get("join_corner_preservation", 0),
        )
        if "flexible_choices" in params:
            from backend.core.part_flexible_choices import apply_flexible_choices

            updated = apply_flexible_choices(updated, params["flexible_choices"])
        return updated
    if kind == "auto-crossover":
        return crossovers(design, history_seed=params.get("history_seed"),
                          frame_scoped=params.get("frame_scoped_crossovers", False))[0]
    if kind == "full-autostaple":
        from backend.api.part_autostaple_command import build_full_autostaple
        from backend.api.routes_assign_sequences import _FullAutostapleBody

        return build_full_autostaple(
            design, _FullAutostapleBody.model_validate({"frame_scoped_crossovers": False, **params}),
            corner_links=params.get("preserve_corner_bridges"),
            junction_routing=params.get("junction_routing", 0),
            join_staple_routing=params.get("join_staple_routing", 0),
            experimental_nicks=params.get("experimental_nicks", 0),
            avoid_single_base_staples=params.get("avoid_single_base_staples", False),
        )[0]
    from backend.core.lattice import make_autobreak, make_merge_short_staples

    return (make_autobreak if kind == "auto-break" else make_merge_short_staples)(
        design
    )
