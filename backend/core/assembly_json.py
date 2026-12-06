"""Fast assembly encoding without changing stdlib numeric round-trip behavior."""
import json
import math
import orjson


def _nonfinite(value):
    if isinstance(value, float):
        return not math.isfinite(value)
    if isinstance(value, dict):
        return any(_nonfinite(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_nonfinite(item) for item in value)
    return False


def dumps(value, indent=2):
    # orjson would silently turn NaN/Infinity into null. Preserve existing
    # behavior for legacy payloads, and arbitrary-precision integer inputs.
    if indent == 2 and not _nonfinite(value):
        try:
            return orjson.dumps(value, option=orjson.OPT_INDENT_2).decode()
        except TypeError:
            pass
    return json.dumps(value, indent=indent)
