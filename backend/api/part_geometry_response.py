"""Lossless compact transport for opening parts; legacy JSON stays unchanged."""
from backend.api.native_geometry_response import native_geometry_response
from backend.api.json_response import ORJSONResponse


def response(payload, wire_format, *, headers=None):
    if wire_format != 'ndgb1':
        return ORJSONResponse(payload, headers=headers)
    if wire_format == 'ndgb1' and 'nucleotides' in payload:
        from backend.core.design_geometry import _compact_geometry_from_nucleotides
        payload = {**payload, 'nucleotides_compact':
                   _compact_geometry_from_nucleotides(payload['nucleotides'])}
        payload.pop('nucleotides')
    result = native_geometry_response(payload, wire_format)
    result.headers.update(headers or {})
    return result


# Keep at most one immutable packet. A cached Response would share mutable
# timing headers across requests. The disk cache targets smaller JSON results.
_last_packet = None


def miter_response(design, embed_straight):
    from fastapi.responses import Response
    from backend.api.display_result_cache import DisplayResult
    from backend.core.native_geometry_binary import MEDIA_TYPE

    from backend.api.geometry_transfer import requested
    if requested.get() is not None:
        payload = miter_payload(design, embed_straight)
        return native_geometry_response(payload, "ndgb1") if payload is not None else None

    global _last_packet
    key = DisplayResult(design, route="miter-ndgb1", straight=embed_straight).key
    cached = _last_packet
    if key and cached and cached[0] == key:
        return Response(cached[1], media_type=MEDIA_TYPE,
                        headers={"Content-Encoding": "identity", "X-NADOC-Display-Cache": "hit"})
    payload = miter_payload(design, embed_straight)
    if payload is None:
        return None
    result = native_geometry_response(payload, "ndgb1")
    if key and len(result.body) <= 256 * 1024**2:
        _last_packet = key, result.body
    return result


def miter_payload(design, embed_straight, *, reuse_arrays=True, helix_ids=None):
    """Build display columns shared by geometry reads and mutation responses."""
    from backend.core.deformation import deformed_helix_axes
    from backend.core.native_compact_geometry import native_compact_geometry

    from backend.core.atomistic import _build_sequence_map
    from backend.core.phase_miter import tail_sites

    # Join templates and residue identities are pose-independent. World
    # coordinates must still be projected separately in each view.
    sites = tail_sites(design)
    inputs = sites, _build_sequence_map(design) if sites else {}
    columns = native_compact_geometry(design, part_view=True, helix_ids=helix_ids, reuse_arrays=reuse_arrays, miter_inputs=inputs)
    if columns is None:
        return None
    payload = dict(nucleotides_compact=columns, helix_axes=deformed_helix_axes(design, helix_ids=helix_ids))
    if embed_straight:
        straight = design.model_copy(update={"deformations": [], "cluster_transforms": []})
        positions = native_compact_geometry(straight, part_view=True, helix_ids=helix_ids, positions_only=True, reuse_arrays=reuse_arrays, miter_inputs=inputs)
        if positions is None:
            return None
        payload.update(straight_positions_by_helix=positions,
                       straight_helix_axes=deformed_helix_axes(straight, helix_ids=helix_ids))
    return payload
