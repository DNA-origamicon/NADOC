"""Checked, frame-addressable derived graphics package. No document execution.

v1: each tile request is one JSON asset with base64-inlined buffers.
v2: every binary buffer is its own content-addressed, losslessly encoded asset
(see ``package_codec``); requests reference them as ``{"$asset": name}``.
Identical buffers across frames are stored once. ``request()`` restores the
exact v1 wire form; ``native_request()`` retains decoded mesh bytes for the
worker's binary sidecar protocol. Both preserve the original attribute bytes.
"""

import base64
import hashlib
import json
import math
from pathlib import Path
import re

from .package_codec import decode, validate_encoding

FORMATS = ("nadoc-dedicated-video-v1", "nadoc-dedicated-video-v2")


class RenderPackage:
    def __init__(self, path, *, manifest="manifest.json"):
        self.path = Path(path).resolve()
        raw = (self.path / manifest).read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        self.spec = json.loads(raw)
        if self.spec["format"] not in FORMATS:
            raise ValueError("Unsupported dedicated package")
        self.encodings = self.spec.get("encodings") or {}
        if self.spec["format"] == FORMATS[1]:
            if set(self.encodings) != set(self.spec["assets"]):
                raise ValueError("Every v2 package asset needs an encoding record")
            for encoding in self.encodings.values():
                validate_encoding(encoding)
        elif self.encodings:
            raise ValueError("v1 packages do not carry asset encodings")
        if any(
            type(self.spec[k]) is not int or not 1 <= self.spec[k] <= 16384
            for k in ("width", "height")
        ):
            raise ValueError("Invalid output dimensions")
        if (
            type(self.spec["fps"]) not in (int, float)
            or not math.isfinite(self.spec["fps"])
            or not 0 < self.spec["fps"] <= 240
        ):
            raise ValueError("Invalid output rate")
        indices = set()
        for frame in self.spec["frames"]:
            if (
                type(frame["index"]) is not int
                or frame["index"] < 0
                or frame["index"] in indices
            ):
                raise ValueError("Invalid output frame identity")
            indices.add(frame["index"])
            if not frame["tiles"]:
                raise ValueError("Frame has no tiles")
            rectangles = []
            for tile in frame["tiles"]:
                view = tile["post"]["tileView"]
                settings = tile["post"]["settings"]
                if settings.get("outline") or settings.get("depthCue"):
                    raise ValueError("Unsupported dedicated figure effects")
                keys = (
                    "left",
                    "top",
                    "coreWidth",
                    "coreHeight",
                    "width",
                    "height",
                    "cropX",
                    "cropY",
                )
                if any(type(view[k]) is not int or view[k] < 0 for k in keys):
                    raise ValueError("Invalid tile rectangle")
                x, y, w, h = (view[k] for k in keys[:4])
                if (
                    not w * h
                    or x + w > self.spec["width"]
                    or y + h > self.spec["height"]
                    or view["cropX"] + w > view["width"]
                    or view["cropY"] + h > view["height"]
                ):
                    raise ValueError("Tile outside output frame")
                if any(
                    x < a + c and a < x + w and y < b + d and b < y + h
                    for a, b, c, d in rectangles
                ):
                    raise ValueError("Overlapping output tiles")
                rectangles.append((x, y, w, h))
            if (
                sum(w * h for _, _, w, h in rectangles)
                != self.spec["width"] * self.spec["height"]
            ):
                raise ValueError("Incomplete output tile coverage")
        if not indices:
            raise ValueError("Package has no frames")
        for name in self.spec["assets"]:
            if not re.fullmatch(r"(assets/[a-f0-9]{64}|request-\d{6}\.json)", name):
                raise ValueError("Invalid package asset path")

    def read(self, name):
        path = self.path / name
        if name not in self.spec["assets"] or path.resolve() != path:
            raise ValueError("Invalid package asset path")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != self.spec["assets"][name]:
            raise ValueError("Package asset checksum mismatch")
        encoding = self.encodings.get(name)
        return decode(data, encoding) if encoding else data

    def _resolve(self, value, binary=False):
        """Replace v2 buffer references by the base64 strings v1 inlined."""
        if isinstance(value, dict):
            if "$asset" in value:
                if set(value) != {"$asset"} or not isinstance(value["$asset"], str):
                    raise ValueError("Invalid package buffer reference")
                raw = self.read(value["$asset"])
                return raw if binary else base64.b64encode(raw).decode("ascii")
            return {k: self._resolve(v, binary) for k, v in value.items()}
        if isinstance(value, list):
            return [self._resolve(v, binary) for v in value]
        return value

    def native_request(self, tile):
        return self.request(tile, binary=True)

    def request(self, tile, *, binary=False):
        data = json.loads(self.read(tile["request"]))
        if self.encodings:
            data = {k: self._resolve(v, binary and k == "meshes") for k, v in data.items()}
        if data.get("emitters"):
            raise ValueError(
                "Dedicated renderer supports Smooth EM, not point-cloud emitters"
            )
        view = tile["post"]["tileView"]
        if (data["width"], data["height"]) != (view["width"], view["height"]):
            raise ValueError("Tile camera/output dimensions disagree")
        if (
            not 0 <= view["left"] < self.spec["width"]
            or not 0 <= view["top"] < self.spec["height"]
        ):
            raise ValueError("Tile outside output frame")
        return data
