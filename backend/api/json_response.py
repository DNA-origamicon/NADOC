"""NumPy-capable JSON for raw CAD payloads without deprecated FastAPI helpers.

These responses intentionally bypass response-model conversion for large array
payloads. Keep the existing encoder options and Starlette response semantics.
"""
import orjson
from starlette.responses import JSONResponse


class ORJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        return orjson.dumps(
            content, option=orjson.OPT_NON_STR_KEYS | orjson.OPT_SERIALIZE_NUMPY
        )
