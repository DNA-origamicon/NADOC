"""Session-owned binary mesh sidecar. No file names are accepted from scene JSON.

Only the service may enable this protocol on a worker command. Uploaded requests
remain ordinary base64 JSON and cannot cause a worker to open a scene-supplied path.
"""
import base64
import json


def json_buffer(value):
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(value).decode("ascii")
    raise TypeError(f"Unsupported render value: {type(value).__name__}")


def write_request(data, source, sidecar):
    with sidecar.open("wb") as stream:
        def encode(value):
            if isinstance(value, (bytes, bytearray, memoryview)):
                offset = stream.tell()
                stream.write(value)
                return {"$buffer": [offset, len(value)]}
            raise TypeError(f"Unsupported render value: {type(value).__name__}")
        # iterencode avoids a second full JSON string even for legacy inline fields.
        with source.open("w") as output:
            for chunk in json.JSONEncoder(default=encode).iterencode(data):
                output.write(chunk)


def read_request(source, binary=False):
    data = json.loads(source.read_text())
    if not binary:
        return data
    raw = memoryview(source.with_suffix(".buffers").read_bytes())
    def resolve(value):
        if isinstance(value, dict):
            if "$buffer" in value:
                span = value["$buffer"]
                if (set(value) != {"$buffer"} or not isinstance(span, list)
                        or len(span) != 2 or any(type(i) is not int or i < 0 for i in span)
                        or sum(span) > len(raw)):
                    raise ValueError("Invalid native buffer span")
                return raw[span[0]:sum(span)]
            return {k: resolve(v) for k, v in value.items()}
        if isinstance(value, list):
            return [resolve(v) for v in value]
        return value
    return resolve(data)
