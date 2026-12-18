"""Affected-helix replacement responses, preserving already solved seam poses."""
from copy import deepcopy

from backend.core.edit_geometry_dependencies import geometry_impact


def _records(before, after, scope, *, straight=False):
    from backend.core.design_geometry import _geometry_for_helices
    from backend.core.corner_seam_placement import corner_insert_links
    from backend.core.corner_seam_projection import (
        export_projection, import_projection, _projection_key, prepare_cached_projection,
    )
    if straight:
        before = before.model_copy(update={'deformations': [], 'cluster_transforms': []})
        after = after.model_copy(update={'deformations': [], 'cluster_transforms': []})
    records = _geometry_for_helices(after, scope, _corner_seams=False)
    links = corner_insert_links(after)
    relevant = [link for link in links if {link.three_prime_helix_id, link.five_prime_helix_id} & scope]
    if not relevant:
        return records
    if straight:
        # The ordinary Corner display host's straight view is explicitly
        # unprojected (corner_background_geometry.geometry), even when its
        # posed view carries solved seam landmarks.
        return records
    cached = export_projection(before)
    if cached is None and prepare_cached_projection(before):
        cached = export_projection(before)
    if cached is None:
        return None
    previous = _geometry_for_helices(before, scope, _corner_seams=False)
    key = lambda n: (n['helix_id'], n['bp_index'], n['direction'])
    old = {key(n): n for n in previous if not n.get('copy_k')}
    new = {key(n): n for n in records if not n.get('copy_k')}
    _, endpoints, inserts = cached
    points = {tuple(site): position for site, position in endpoints}
    frames = ('backbone_position', 'base_position', 'base_normal', 'axis_tangent')
    unchanged = {site for site in old.keys() & new.keys()
                 if all(old[site].get(field) == new[site].get(field) for field in frames)}
    for link in relevant:
        for end in ('three_prime', 'five_prime'):
            site = (getattr(link, end + '_helix_id'), getattr(link, end + '_bp'),
                    getattr(link, end + '_direction').value)
            if site[0] not in scope:
                continue
            a, b = old.get(site), new.get(site)
            if a is None or b is None or site not in points or link.id not in inserts:
                return None
            # Exact underlying frames, not a distance tolerance or a guessed
            # neighborhood. Connectivity and placement owner were checked above.
            if site not in unchanged:
                return None
            b['corner_native_backbone'] = a['backbone_position']
            b['backbone_position'] = list(points[site])
            b['placement_source'] = 'corner-seam-o5-v1'
            b.setdefault('corner_inserts', {})[link.id] = deepcopy(inserts[link.id])
    # Every changed helix was checked; other frames and all link definitions
    # are unchanged. Retain this exact derived placement for the next edit/undo.
    import_projection([_projection_key(after), endpoints, inserts])
    return records


def replacement_geometry(before, after, report, *, full_feature_log=True):
    from backend.api.crud import _design_response
    from backend.api.doc_context import should_skip_geometry
    from backend.core.design_geometry import _compact_geometry_from_nucleotides, _positions_by_helix
    from backend.api.mark_geometry import mark_geometry
    marks = mark_geometry(before, after)
    if marks is not None:
        return {**_design_response(after, report, full_feature_log=full_feature_log), **marks}
    impact = geometry_impact(before, after)
    if impact is None:
        return None
    if impact.appearance_only:
        return {**_design_response(after, report, full_feature_log=full_feature_log),
                'geometry_unchanged': True, 'appearance_changed': True,
                'sequence_changed': impact.sequence_changed, 'geometry_update_kind': 'appearance'}
    if should_skip_geometry():
        return {**_design_response(after, report, full_feature_log=full_feature_log),
                'deferred_geometry_helix_ids': sorted(impact.helices)}
    records = _records(before, after, impact.helices)
    if records is None:
        return None
    straight = _records(before, after, impact.helices, straight=True)
    if straight is None:
        return None
    return {**_design_response(after, report, full_feature_log=full_feature_log),
            'nucleotides_compact': _compact_geometry_from_nucleotides(records),
            'partial_geometry': True, 'changed_helix_ids': sorted(impact.helices),
            'straight_positions_by_helix': _positions_by_helix(straight),
            'straight_geometry_partial': True, 'geometry_update_kind': 'affected-helices'}
