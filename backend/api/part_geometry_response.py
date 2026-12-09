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
