"""NumPy-capable JSON for raw CAD payloads without deprecated FastAPI helpers.

These responses intentionally bypass response-model conversion for large array
payloads. Keep the existing encoder options and Starlette response semantics.
"""
import orjson
from starlette.responses import JSONResponse


class ORJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        # Final transport boundary, after any complete display/cache writes.
        if isinstance(content, dict) and ('nucleotides_compact' in content
                or 'positions_by_helix' in content or 'straight_positions_by_helix' in content):
            from backend.api.geometry_transfer import encode
            content = encode(content)
        return orjson.dumps(
            content, option=orjson.OPT_NON_STR_KEYS | orjson.OPT_SERIALIZE_NUMPY
        )
