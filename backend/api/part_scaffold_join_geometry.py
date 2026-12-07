"""Read-only final geometry acceptance for routing an authored HC End to side join."""


def honeycomb_join_groups(design):
    from backend.core.models import LatticeType
    from backend.core.part_history_proof import command_rows

    if design.lattice_type != LatticeType.HONEYCOMB:
        return None
    from backend.core.scaffold_corner_preservation import active_entries
    design = design.model_copy(update={'feature_log': active_entries(design)})
    fixed, moving = set(), set()
    clusters = {c.id: set(c.helix_ids) for c in design.cluster_transforms}
    count = sum(1 + len(getattr(f, 'children', [])) for f in design.feature_log)
    found = False
    for _, kind, params in command_rows(design, count):
        if (kind == 'cluster-join' and params.get('_proof_version') == 1
                and params.get('method') == 'end_to_side' and params.get('algorithm_version', 0) >= 6):
            found = True
            fixed.update(clusters.get(params.get('fixed_cluster_id'), ()))
            moving.update(clusters.get(params.get('moving_cluster_id'), ()))
    return (fixed, moving) if found else None


def check_routed_join(before, after, *, model=None):
    """Reject invalid atoms atomically; do not refit, move or replace any geometry."""
    groups = honeycomb_join_groups(before)
    if groups is None:
        return
    from backend.api.part_corner_join_commands import geometry_report
    from backend.core.corner_scaffold_policy import native_corner_links

    fixed, moving = groups
    checks = geometry_report(after, {f.id for f in native_corner_links(before)}, moving, fixed,
        added_crossover_ids={x.id for x in after.crossovers} - {x.id for x in before.crossovers}, details=True, model=model)
    problems = []
    clashes = checks['join_clashes'] + checks['other_contacts']
    if clashes:
        problems.append(f"{clashes} atom clashes")
    if checks['ring_piercings']:
        problems.append(f"{checks['ring_piercings']} ring piercings")
    if checks['max_seam_bond_nm'] > .2:
        problems.append(f"a {checks['max_seam_bond_nm']:.3f} nm Join bond (limit 0.200 nm)")
    if problems:
        raise ValueError('Autoscaffold would leave invalid HC Join geometry: ' + ', '.join(problems) +
                         '. The existing corner atoms must be revalidated after routing; original design retained.')
