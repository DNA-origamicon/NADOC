"""Local dedicated OptiX movie runner: no HTTP server, Node or browser."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import time

import numpy as np
from PIL import Image

from .dedicated_gpu import DedicatedGPU
from .dedicated_package import RenderPackage
from .dedicated_tiles import frame_plan
from .optix_service import OptixSession
from .dedicated_stream import FrameStream, StreamCancelled, package_frames


class RenderCancelled(Exception):
    pass


async def cancellable_frame(session, request, cancel_file, progress=None):
    if cancel_file is None and progress is None:
        return await session.render(request)
    task = asyncio.create_task(session.render(request))
    try:
        while not task.done():
            if cancel_file and Path(cancel_file).exists():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                raise RenderCancelled("Cancellation requested")
            if progress: progress(getattr(session,"progress",{}))
            await asyncio.wait({task}, timeout=0.25)
        return await task
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def save_report(path, report):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2) + "\n")
    temporary.replace(path)


def encode(directory, spec, format, cancel_file=None):
    import imageio_ffmpeg

    target = directory / f"video.{format}"
    temporary = directory / f"video.partial.{format}"
    codec = (
        ["-c:v", "libx264", "-crf", "18", "-movflags", "+faststart"]
        if format == "mp4"
        else ["-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0"]
    )
    # Composite alpha against black, matching the browser's opaque video canvas.
    try:
        process = subprocess.Popen(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-framerate",
                str(spec["fps"]),
                "-i",
                str(directory / "frame-%06d.png"),
                "-f",
                "lavfi",
                "-i",
                f"color=c=black:s={spec['width']}x{spec['height']}:r={spec['fps']}",
                "-filter_complex_threads",
                "1",
                "-filter_complex",
                "[1:v][0:v]overlay=shortest=1:format=auto,format=yuv420p",
                "-frames:v",
                str(len(spec["frames"])),
                *codec,
                "-threads",
                "2",
                str(temporary),
            ],
        )
        try:
            while process.poll() is None:
                if cancel_file and Path(cancel_file).exists():
                    raise RenderCancelled("Encoding cancelled")
                time.sleep(.1)
            if process.returncode: raise RuntimeError("Video encoding failed")
        finally:
            if process.poll() is None:
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


async def render(
    package,
    output,
    *,
    resume=False,
    format="mp4",
    cancel_file=None,
    allow_software=False,
    on_progress=None,
):
    started = time.perf_counter()
    stream = FrameStream(package) if (Path(package)/"stream.json").exists() else None
    source = RenderPackage(package, manifest="frame-000000.json" if stream else "manifest.json")
    identity = stream.digest if stream else source.digest
    output = Path(output)
    if any(source.spec[k] % 2 for k in ("width", "height")):
        raise ValueError("MP4/WebM output requires even dimensions")
    if output.exists() and not resume:
        raise FileExistsError(output)
    if resume and output.exists() and not (output / "report.json").exists():
        raise ValueError("Resume requires an existing dedicated-renderer report")
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "report.json"
    report = (
        json.loads(report_path.read_text())
        if resume and report_path.exists()
        else {"package_sha256": identity, "frames": [], "status": "preparing"}
    )
    if report["package_sha256"] != identity:
        raise ValueError("Resume package changed")
    completed = {row["ordinal"]: row for row in report["frames"]}
    if sorted(completed) != list(range(len(completed))):
        raise ValueError("Resume frames must be a completed prefix")
    for ordinal, row in completed.items():
        path = output / f"frame-{ordinal:06d}.png"
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Completed frame changed")
    save_report(report_path, report)
    session = OptixSession()
    gpu = None
    volumes = []
    scene_ready = False
    try:
        if cancel_file and Path(cancel_file).exists():
            report["status"] = "cancelled"
            return report
        gpu = DedicatedGPU(
            json.loads(
                source.read(source.spec["frames"][0]["tiles"][0]["post"]["shaders"])
            ),
            allow_software=allow_software,
        )
        await session.start()
        report.update(
            device=session.device,
            compositor=gpu.device,
            startup_ms=(time.perf_counter() - started) * 1000,
            status="rendering",
        )
        report.pop("error", None)
        save_report(report_path, report)
        retained_scene = None
        async for ordinal, source, frame in (stream.frames(cancel_file, on_progress) if stream else package_frames(source)):
            if ordinal in completed and stream and completed[ordinal].get("input_sha256") != source.digest:
                raise ValueError("Completed stream frame changed")
            begin = time.perf_counter()
            rows = []
            image = np.zeros((source.spec["height"], source.spec["width"], 4), np.uint8)
            plan = frame_plan(source, frame)
            plan_ms = (time.perf_counter() - begin) * 1000
            for request, post, read in plan:
                if cancel_file and Path(cancel_file).exists():
                    report["status"] = "cancelled"
                    return report
                load = time.perf_counter()
                if "meshes" in request:
                    retained_scene = dict(request)
                elif retained_scene is not None:
                    retained_scene.update(
                        {k: v for k, v in request.items() if k != "reuse_scene"}
                    )
                if ordinal in completed:
                    continue
                if not scene_ready:
                    if retained_scene is None:
                        raise ValueError("Initial native scene missing")
                    request = {**retained_scene, **request}
                    request.pop("reuse_scene", None)
                if "volumes" in request:
                    volumes = request["volumes"]
                loaded = time.perf_counter()
                pixels = await cancellable_frame(session, request, cancel_file,
                    (lambda p:on_progress({"stage":"rendering","completed":ordinal,
                        "fraction":(len(rows)+(p.get("fraction") or 0))/len(plan),
                        "detail":p.get("label","Rendering native frame")})) if on_progress else None)
                traced = time.perf_counter()
                scene_ready = True
                rgba = gpu.compose(pixels, request, post, volumes, read)
                view = post["tileView"]
                x, y, w, h = (
                    view[k] for k in ("left", "top", "coreWidth", "coreHeight")
                )
                cx, cy = view["cropX"], view["cropY"]
                image[y : y + h, x : x + w] = rgba[cy : cy + h, cx : cx + w]
                rows.append(
                    {
                        "load_ms": (loaded - load) * 1000,
                        "native_ms": (traced - loaded) * 1000,
                        "composite_ms": (time.perf_counter() - traced) * 1000,
                        "native": dict(session.stats),
                    }
                )
                print(
                    json.dumps(
                        {
                            "stage": "rendering",
                            "frame": frame["index"],
                            "tiles_complete": len(rows),
                            "tiles": len(plan),
                        }
                    ),
                    flush=True,
                )
            if ordinal in completed:
                continue
            path = output / f"frame-{ordinal:06d}.png"
            temporary = path.with_suffix(".tmp")
            Image.fromarray(image).save(temporary, format="PNG")
            temporary.replace(path)
            report["frames"].append(
                {
                    "ordinal": ordinal,
                    "source_frame": frame["index"],
                    "input_sha256": source.digest,
                    "completed_at": time.time(),
                    "device": session.device,
                    "compositor": gpu.device,
                    "frame_ms": (time.perf_counter() - begin) * 1000,
                    "plan_ms": plan_ms,
                    "tiles": rows,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
            save_report(report_path, report)
            if on_progress:
                on_progress({"stage":"rendering", "completed":ordinal+1, "checkpoint":True,
                             "fraction":0, "detail":f"Rendered frame {ordinal+1}"})
        if cancel_file and Path(cancel_file).exists():
            report["status"] = "cancelled"
            return report
        if on_progress: on_progress({"stage":"encoding","completed":len(report["frames"]),"checkpoint":True,"detail":"Encoding video"})
        report["status"] = "encoding"
        save_report(report_path, report)
        encoding = time.perf_counter()
        print(
            json.dumps(
                {
                    "stage": "encoding",
                    "format": format,
                    "frames_complete": len(report["frames"]),
                }
            ),
            flush=True,
        )
        encode(output, stream.encode_spec if stream else source.spec, format, cancel_file)
        report.update(
            status="complete",
            encode_ms=(time.perf_counter() - encoding) * 1000,
            total_ms=(time.perf_counter() - started) * 1000,
            median_frame_ms=statistics.median(
                row["frame_ms"] for row in report["frames"]
            ),
        )
        return report
    except (RenderCancelled, StreamCancelled):
        report["status"] = "cancelled"
        return report
    except BaseException as error:
        report.update(
            status="cancelled"
            if isinstance(error, (KeyboardInterrupt, asyncio.CancelledError))
            else "failed",
            error=str(error),
        )
        raise
    finally:
        try:
            await session.close()
        finally:
            if gpu:
                gpu.close()
            save_report(report_path, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--format", choices=["mp4", "webm"], default="mp4")
    parser.add_argument("--cancel-file", type=Path)
    args = parser.parse_args()
    report = asyncio.run(
        render(
            args.package,
            args.output,
            resume=args.resume,
            format=args.format,
            cancel_file=args.cancel_file,
        )
    )
    print(json.dumps(report))


if __name__ == "__main__":
    main()
