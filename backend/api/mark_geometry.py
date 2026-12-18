"""Local replacements for changes confined to helix sampling and strand bases."""
from backend.api.doc_context import should_skip_geometry
from backend.api.geometry_transfer import requested
from backend.core.part_history_contract import FIELD_ROLES
from backend.core.feature_sequence_effects import STRAND_SEQUENCE_FIELDS


def mark_geometry(before, after):
    if not requested.get() or should_skip_geometry() or before is None or before.id != after.id:
        return None
    if len(before.helices) != len(after.helices) or len(before.strands) != len(after.strands):
        return None
    scope = frozenset(b.id for a, b in zip(before.helices, after.helices) if a.loop_skips != b.loop_skips)
    # Widely distributed marks are cheaper as a single binary row update.
    if not scope or len(scope) * 2 > len(after.helices):
        return None
    if (set(type(after).model_fields) - FIELD_ROLES.keys()
            or any(getattr(before, name) != getattr(after, name)
                   for name, role in FIELD_ROLES.items()
                   if role == 'authoring' and name not in {'helices', 'strands'})):
        return None
    if any(a != b.model_copy(update={'loop_skips': a.loop_skips})
           for a, b in zip(before.helices, after.helices)):
        return None
    for a, b in zip(before.strands, after.strands):
        if a != b and a != b.model_copy(update={k: getattr(a, k) for k in STRAND_SEQUENCE_FIELDS}):
            return None
    # Fitted base orientation can change anywhere along a resampled strand.
    from backend.core.display_array_cache import placement_keys
    if any(h.phase_miter for h in after.helices) or placement_keys(after) is None:
        return None
    from backend.api.crud import _has_effective_display_pose
    from backend.api.part_geometry_response import miter_payload
    from backend.core.native_compact_geometry import geometry_arrays_to_lists
    paired = _has_effective_display_pose(after)
    payload = miter_payload(after, paired, helix_ids=scope)
    if payload is None:
        return None
    return dict(geometry_arrays_to_lists(payload), partial_geometry=True,
                changed_helix_ids=sorted(scope), straight_geometry_partial=paired)


def mark_response(before, after, report, **extra):
    from backend.api.crud import _design_response, _has_effective_display_pose
    from backend.api.native_geometry_response import native_geometry_response
    from backend.api.part_geometry_response import miter_payload
    payload = {**_design_response(after, report), **extra}
    if requested.get() and not should_skip_geometry():
        geometry = mark_geometry(before, after)
        if geometry is None:
            geometry = miter_payload(after, _has_effective_display_pose(after))
        if geometry is not None:
            return native_geometry_response({**payload, **geometry}, 'ndgb1')
    return payload
