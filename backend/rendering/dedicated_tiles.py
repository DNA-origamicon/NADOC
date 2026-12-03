"""Combine known-frame depth tiles and remove redundant native tile submissions."""

import numpy as np


def full_projection(projection, view, width, height):
    transform = np.eye(4)
    transform[0, 0] = width / view["width"]
    transform[1, 1] = height / view["height"]
    transform[0, 3] = (width - 2 * view["x"] - view["width"]) / view["width"]
    transform[1, 3] = (2 * view["y"] + view["height"] - height) / view["height"]
    return (
        (np.linalg.inv(transform) @ np.asarray(projection).reshape(4, 4).T)
        .T.ravel()
        .tolist()
    )


def frame_plan(source, frame, *, combine=True):
    request_for = getattr(source, "native_request", source.request)
    tiles = frame["tiles"]
    width, height = source.spec["width"], source.spec["height"]
    if not combine or len(tiles) == 1 or max(width, height) > 2048:
        return [(request_for(tile), tile["post"], source.read) for tile in tiles]
    first = request_for(tiles[0])
    post = tiles[0]["post"]
    view = post["tileView"]
    projection = full_projection(first["camera"]["projection"], view, width, height)
    depth = np.empty((height, width), dtype="<f4")
    for tile in tiles:
        request = first if tile is tiles[0] else request_for(tile)
        part = tile["post"]
        v = part["tileView"]
        if (
            request["camera"]["matrix"] != first["camera"]["matrix"]
            or part["cells"] != post["cells"]
            or part["settings"] != post["settings"]
            or part["shaders"] != post["shaders"]
            or request["camera"].get("orthographic")
            != first["camera"].get("orthographic")
            or any(
                request.get(k) != first.get(k)
                for k in (
                    "samples",
                    "sample_offset",
                    "sample_total",
                    "adaptive_sampling",
                )
            )
        ):
            raise ValueError("Cannot combine tiles with changing scene state")
        if tile is not tiles[0] and set(request) - {
            "width",
            "height",
            "camera",
            "samples",
            "sample_offset",
            "sample_total",
            "adaptive_sampling",
            "reuse_scene",
        }:
            raise ValueError("Unexpected within-frame scene update")
        if not np.allclose(
            full_projection(request["camera"]["projection"], v, width, height),
            projection,
            atol=1e-10,
        ):
            raise ValueError("Tile projections disagree on the full camera")
        raw = np.frombuffer(source.read(part["depth"]), dtype="<f4").reshape(
            v["height"], v["width"]
        )[::-1]
        x, y, w, h = (v[k] for k in ("left", "top", "coreWidth", "coreHeight"))
        cx, cy = v["cropX"], v["cropY"]
        depth[y : y + h, x : x + w] = raw[cy : cy + h, cx : cx + w]
    packed = depth[::-1].tobytes()
    return [
        (
            {
                **first,
                "width": width,
                "height": height,
                "camera": {**first["camera"], "projection": projection},
            },
            {
                **post,
                "depth": "combined-depth",
                "tileView": {
                    "width": width,
                    "height": height,
                    "left": 0,
                    "top": 0,
                    "coreWidth": width,
                    "coreHeight": height,
                    "cropX": 0,
                    "cropY": 0,
                },
            },
            lambda name: packed if name == "combined-depth" else source.read(name),
        )
    ]
