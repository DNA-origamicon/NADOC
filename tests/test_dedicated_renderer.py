"""Dedicated package integrity, tile assembly and restart contracts."""

import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

import numpy as np
from PIL import Image
import pytest

from backend.rendering.dedicated_package import RenderPackage
from backend.rendering import dedicated_renderer as runner
from backend.rendering.dedicated_tiles import full_projection, frame_plan


def fixture_package(path):
    path.mkdir()
    assets = {}

    def asset(value, name):
        raw = json.dumps(value).encode()
        (path / name).write_bytes(raw)
        assets[name] = hashlib.sha256(raw).hexdigest()
        return name

    shader_name = "assets/" + "0" * 64
    (path / "assets").mkdir()
    asset({}, shader_name)
    requests = [
        {"meshes": [], "volumes": [], "width": 4, "height": 4},
        {"reuse_scene": True, "width": 4, "height": 4},
    ]
    frames = []
    for index, request in enumerate(requests):
        name = asset(request, f"request-{index:06d}.json")
        frames.append(
            {
                "index": 45 + index,
                "tiles": [
                    {
                        "request": name,
                        "post": {
                            "settings": {},
                            "shaders": shader_name,
                            "cells": [],
                            "tileView": {
                                "width": 4,
                                "height": 4,
                                "coreWidth": 2,
                                "coreHeight": 2,
                                "left": 0,
                                "top": 0,
                                "cropX": 1,
                                "cropY": 1,
                            },
                        },
                    }
                ],
            }
        )
    spec = {
        "format": "nadoc-dedicated-video-v1",
        "width": 2,
        "height": 2,
        "fps": 30,
        "frames": frames,
        "assets": assets,
    }
    (path / "manifest.json").write_text(json.dumps(spec))
    return spec


def test_integrity_and_tile_contract(tmp_path):
    path = tmp_path / "package"
    spec = fixture_package(path)
    package = RenderPackage(path)
    assert package.request(spec["frames"][0]["tiles"][0])["meshes"] == []
    (path / "request-000000.json").write_text("{}")
    with pytest.raises(ValueError, match="checksum"):
        package.request(spec["frames"][0]["tiles"][0])


@pytest.mark.parametrize("fault", ["outside", "overlap", "missing", "path"])
def test_package_rejects_invalid_layout(tmp_path, fault):
    path = tmp_path / "package"
    spec = fixture_package(path)
    tile = spec["frames"][0]["tiles"][0]
    if fault == "outside":
        tile["post"]["tileView"]["left"] = 2
    if fault == "overlap":
        spec["frames"][0]["tiles"].append(tile)
    if fault == "missing":
        tile["post"]["tileView"]["coreWidth"] = 1
    if fault == "path":
        spec["assets"]["../outside"] = "0" * 64
    (path / "manifest.json").write_text(json.dumps(spec))
    with pytest.raises(ValueError):
        RenderPackage(path)


def mock_runtime(monkeypatch, cancel=None):
    sessions = []

    class Session:
        device = "fixture"
        stats = {"render_ms": 1}

        def __init__(self):
            self.requests = []
            self.closed = False
            sessions.append(self)

        async def start(self):
            return self

        async def render(self, request):
            self.requests.append(request)
            if cancel and len(self.requests) == 1:
                cancel.touch()
            return b"fixture"

        async def close(self):
            self.closed = True

    class GPU:
        device = "fixture"

        def __init__(self, *args, **kwargs):
            pass

        def compose(self, *args):
            a = np.zeros((4, 4, 4), np.uint8)
            a[1:3, 1:3] = [12, 34, 56, 255]
            return a

        def close(self):
            pass

    monkeypatch.setattr(runner, "OptixSession", Session)
    monkeypatch.setattr(runner, "DedicatedGPU", GPU)
    monkeypatch.setattr(runner, "encode", lambda *args: None)
    return sessions


def test_cancel_resume_rebuilds_scene_and_preserves_completed_frame(
    tmp_path, monkeypatch
):
    path = tmp_path / "package"
    fixture_package(path)
    output = tmp_path / "output"
    cancel = tmp_path / "cancel"
    sessions = mock_runtime(monkeypatch, cancel)
    first = asyncio.run(runner.render(path, output, cancel_file=cancel))
    assert (
        first["status"] == "cancelled"
        and len(first["frames"]) == 1
        and sessions[0].closed
    )
    completed = (output / "frame-000000.png").read_bytes()
    cancel.unlink()
    sessions = mock_runtime(monkeypatch)
    second = asyncio.run(runner.render(path, output, resume=True))
    assert second["status"] == "complete" and len(second["frames"]) == 2
    assert (output / "frame-000000.png").read_bytes() == completed
    assert "meshes" in sessions[0].requests[0] and sessions[0].closed
    np.testing.assert_array_equal(
        np.asarray(Image.open(output / "frame-000001.png")),
        np.tile([12, 34, 56, 255], (2, 2, 1)),
    )


def test_resume_does_not_overwrite_foreign_directory(tmp_path, monkeypatch):
    path = tmp_path / "package"
    fixture_package(path)
    output = tmp_path / "output"
    output.mkdir()
    mock_runtime(monkeypatch)
    with pytest.raises(ValueError, match="report"):
        asyncio.run(runner.render(path, output, resume=True))


def test_full_projection_recovers_perspective_camera():
    full = np.array([[2, 0, 0, 0], [0, 3, 0, 0], [0, 0, -1, -2], [0, 0, -1, 0]], float)
    width, height = 1920, 1080
    view = {"x": 954, "y": 534, "width": 966, "height": 546}
    transform = np.eye(4)
    transform[0, 0] = width / 966
    transform[1, 1] = height / 546
    transform[0, 3] = (width - 2 * 954 - 966) / 966
    transform[1, 3] = (2 * 534 + 546 - height) / 546
    np.testing.assert_allclose(
        full_projection((transform @ full).T.ravel(), view, width, height),
        full.T.ravel(),
        atol=1e-12,
    )


def test_full_frame_plan_stitches_depth_and_submits_scene_once():
    full = np.diag([2.0, 3.0, -1.0, 1.0])
    tiles = []
    requests = {}
    depths = {}
    expected = np.arange(16, dtype="<f4").reshape(4, 4)
    for index, (x, y) in enumerate(((0, 0), (2, 0), (0, 2), (2, 2))):
        transform = np.eye(4)
        transform[0, 0] = transform[1, 1] = 2
        transform[0, 3] = (4 - 2 * x - 2) / 2
        transform[1, 3] = (2 * y + 2 - 4) / 2
        view = dict(
            x=x,
            y=y,
            width=2,
            height=2,
            left=x,
            top=y,
            coreWidth=2,
            coreHeight=2,
            cropX=0,
            cropY=0,
        )
        requests[index] = {
            "width": 2,
            "height": 2,
            "samples": 16,
            "camera": {
                "matrix": np.eye(4).T.ravel().tolist(),
                "projection": (transform @ full).T.ravel().tolist(),
            },
            **({"meshes": ["retained"]} if index == 0 else {"reuse_scene": True}),
        }
        depths[str(index)] = expected[y : y + 2, x : x + 2][::-1].tobytes()
        tiles.append(
            {
                "request": index,
                "post": {
                    "tileView": view,
                    "depth": str(index),
                    "cells": [],
                    "settings": {},
                    "shaders": "shared",
                },
            }
        )

    class Source:
        spec = {"width": 4, "height": 4}

        def request(self, tile):
            return requests[tile["request"]]

        def read(self, name):
            return depths[name]

    plan = frame_plan(Source(), {"tiles": tiles})
    assert len(plan) == 1
    request, post, read = plan[0]
    assert (
        request["meshes"] == ["retained"] and request["width"] == request["height"] == 4
    )
    np.testing.assert_allclose(request["camera"]["projection"], full.T.ravel())
    np.testing.assert_array_equal(
        np.frombuffer(read(post["depth"]), dtype="<f4").reshape(4, 4)[::-1], expected
    )
    requests[1]["samples"] = 8
    with pytest.raises(ValueError, match="changing scene"):
        frame_plan(Source(), {"tiles": tiles})


def test_cancellation_interrupts_native_request(tmp_path):
    cancel = tmp_path / "cancel"

    async def check():
        stopped = asyncio.Event()

        class Session:
            async def render(self, request):
                try:
                    cancel.touch()
                    await asyncio.Event().wait()
                finally:
                    stopped.set()

        with pytest.raises(runner.RenderCancelled):
            await asyncio.wait_for(runner.cancellable_frame(Session(), {}, cancel), 2)
        assert stopped.is_set()

    asyncio.run(check())


def test_portable_runtime_imports_outside_checkout(tmp_path):
    from scripts.package_dedicated_renderer import bundle

    archive = tmp_path / "runtime.tar.gz"
    receipt = bundle(archive)
    assert "native/smooth_em/volume.cpp" in receipt
    assert "native/dedicated_renderer/THREE_LICENSE.txt" in receipt
    assert not any(name.startswith(("workspace/", "frontend/")) for name in receipt)
    root = tmp_path / "extracted"
    with tarfile.open(archive) as stream:
        stream.extractall(root, filter="data")
    for name, digest in receipt.items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
    import sys

    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    check = subprocess.run(
        [sys.executable, "-m", "backend.rendering.dedicated_renderer", "--help"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert check.returncode == 0, check.stderr
    assert "--resume" in check.stdout


@pytest.mark.parametrize("format,codec",[("mp4","h264"),("webm","vp9")])
def test_video_encoding_decodes_all_frames_and_flattens_alpha(tmp_path,format,codec):
    imageio_ffmpeg = pytest.importorskip("imageio_ffmpeg")

    for ordinal in range(3):
        pixels = np.zeros((16, 16, 4), dtype=np.uint8)
        pixels[:] = [255, 0, 0, 128]
        Image.fromarray(pixels).save(tmp_path / f"frame-{ordinal:06d}.png")
    target = runner.encode(
        tmp_path, {"width": 16, "height": 16, "fps": 30, "frames": [0, 1, 2]}, format
    )
    reader = imageio_ffmpeg.read_frames(str(target))
    metadata = next(reader)
    frames = list(reader)
    assert metadata["size"] == (16, 16) and metadata["fps"] == 30
    assert len(frames) == 3 and metadata["codec"] == codec
    pixels = np.frombuffer(frames[0], dtype=np.uint8).reshape(16, 16, 3)
    np.testing.assert_allclose(pixels[8, 8], [128, 0, 0], atol=3)
    assert not (tmp_path / f"video.partial.{format}").exists()


@pytest.mark.skipif(
    os.environ.get("NADOC_TEST_DEDICATED_GPU") != "1",
    reason="Explicit hardware compositor check",
)
def test_real_gpu_shared_shaders_and_color_oracle():
    from backend.rendering.dedicated_gpu import DedicatedGPU

    root = Path(__file__).resolve().parents[1]
    shaders = json.loads(
        subprocess.check_output(
            [
                "node",
                "--input-type=module",
                "-e",
                "import {dedicatedShaders} from './frontend/src/scene/photo_renderer/dedicated_capture.js';console.log(JSON.stringify(dedicatedShaders()))",
            ],
            cwd=root,
        )
    )
    gpu = DedicatedGPU(shaders)
    try:
        pixels = np.ones((8, 8, 4), dtype="<f4")
        pixels[:, :, :3] = [0.1, 0.2, 0.3]
        request = {
            "width": 8,
            "height": 8,
            "camera": {
                "matrix": np.eye(4).T.ravel().tolist(),
                "projection": np.eye(4).T.ravel().tolist(),
            },
        }
        post = {
            "settings": {
                "pathTraceDenoise": True,
                "exposure": 1,
                "contrast": 1,
                "saturation": 1,
            },
            "cells": [],
            "depth": "depth",
        }
        result = gpu.compose(
            pixels.tobytes(),
            request,
            post,
            [],
            lambda name: np.ones((8, 8), dtype="<f4").tobytes(),
        )
        color = np.array([0.1, 0.2, 0.3]) / 0.6
        color = (
            np.array(
                [
                    [0.59719, 0.35458, 0.04823],
                    [0.076, 0.90834, 0.01566],
                    [0.0284, 0.13383, 0.83777],
                ]
            )
            @ color
        )
        color = (color * (color + 0.0245786) - 0.000090537) / (
            color * (0.983729 * color + 0.432951) + 0.238081
        )
        color = np.clip(
            np.array(
                [
                    [1.60475, -0.53108, -0.07367],
                    [-0.10208, 1.10813, -0.00605],
                    [-0.00327, -0.07276, 1.07602],
                ]
            )
            @ color,
            0,
            1,
        )
        color = (
            np.where(
                color <= 0.0031308, color * 12.92, 1.055 * color ** (1 / 2.4) - 0.055
            )
            * 255
        )
        np.testing.assert_allclose(result[4, 4, :3], color, atol=1)
        assert np.all(result[:, :, 3] == 255)
        # Constant intensity tetrahedron: at x=y=-.375 the exact ray length is
        # .375 nm. The shared emission transfer gives alpha .2*.375 = .075.
        arrays = {
            "p0": [[1, -1, 0]],
            "p1": [[-1, -1, 0]],
            "p2": [[-1, 1, 0]],
            "p3": [[-1, -1, 1]],
            "b0": [[0.5, 0, 0, 0.5]],
            "b1": [[-0.5, -0.5, -1, 0]],
            "b2": [[0, 0.5, 0, 0.5]],
            "values": [[100] * 4],
        }
        binary = {
            name: np.array(value, dtype="<f4").tobytes()
            for name, value in arrays.items()
        }
        binary["depth"] = np.ones((8, 8), dtype="<f4").tobytes()
        spec = {
            "palette": base64.b64encode(
                np.ones((256, 4), dtype="<f4").tobytes()
            ).decode(),
            "minimum": 3,
            "colorLow": 0.1,
            "colorHigh": 100,
            "weight": 1,
        }
        post["settings"]["pathTraceDenoise"] = False
        post["cells"] = [{name: name for name in arrays}]
        integrated = gpu.compose(
            np.zeros_like(pixels).tobytes(), request, post, [spec], binary.__getitem__
        )
        assert abs(int(integrated[5, 2, 3]) - 19) <= 1
        np.testing.assert_array_equal(integrated[5, 2, :3], [255] * 3)
        binary["depth"] = np.full(
            (8, 8), 0.5, dtype="<f4"
        ).tobytes()  # Opaque surface at z=0.
        clipped = gpu.compose(
            np.zeros_like(pixels).tobytes(), request, post, [spec], binary.__getitem__
        )
        assert np.all(clipped == 0)
    finally:
        gpu.close()
