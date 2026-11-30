"""Replay a captured Appearance package locally and compare its matched baseline.

Run under just validate-safe; captures are produced by
experiments/runpod_video/run.py --capture-dedicated in an isolated browser.
"""

import argparse
import asyncio
import json
from pathlib import Path
import statistics

import numpy as np
from PIL import Image

from backend.rendering.dedicated_renderer import render
from backend.rendering.dedicated_package import RenderPackage


def compare(package, output):
    package, output = Path(package), Path(output)
    baseline = json.loads((package / "report.json").read_text())
    native = json.loads((output / "report.json").read_text())
    source = RenderPackage(package)
    if native.get("package_sha256") != source.digest:
        raise ValueError("Comparison output belongs to a different package")
    if baseline.get("package_only"):
        raise ValueError(
            "A matched comparison requires --capture-dedicated, not --capture-only"
        )
    if native.get("status") != "complete" or len(native["frames"]) != len(
        baseline["rows"]
    ):
        raise ValueError("Comparison requires complete, matching frame counts")
    rows = []
    for ordinal, row in enumerate(native["frames"]):
        before = np.asarray(
            Image.open(package / f"frame-{ordinal}.png").convert("RGBA"), dtype=float
        )
        after = np.asarray(
            Image.open(output / f"frame-{ordinal:06d}.png").convert("RGBA"), dtype=float
        )
        delta = after - before
        # RGBA PNGs are straight alpha; compare visible color over video black too.
        visible = (
            after[:, :, :3] * after[:, :, 3:4] / 255
            - before[:, :, :3] * before[:, :, 3:4] / 255
        )
        b = baseline["rows"][ordinal]
        captured = sum(
            t.get("capture_ms", 0) for t in b["diagnostics"]["profile"]["tiles"]
        )
        base_ms = b["frame_ms"] - captured
        rows.append(
            {
                "source_frame": row["source_frame"],
                "browser_frame_ms": b["frame_ms"],
                "capture_ms": captured,
                "browser_excluding_post_capture_ms": base_ms,
                "dedicated_frame_ms": row["frame_ms"],
                "speedup_excluding_post_capture": base_ms / row["frame_ms"],
                "rgb_rmse_255": float(np.sqrt(np.mean(delta[:, :, :3] ** 2))),
                "visible_rgb_rmse_255": float(np.sqrt(np.mean(visible**2))),
                "visible_rgb_p99_255": float(np.quantile(np.abs(visible), 0.99)),
                "alpha_rmse_255": float(np.sqrt(np.mean(delta[:, :, 3] ** 2))),
            }
        )
    result = {
        "frames": rows,
        "device": native["device"],
        "compositor": native["compositor"],
        "median_browser_excluding_post_capture_ms": statistics.median(
            r["browser_excluding_post_capture_ms"] for r in rows
        ),
        "median_dedicated_ms": statistics.median(r["dedicated_frame_ms"] for r in rows),
        "native_startup_ms": native["startup_ms"],
        "native_encoding_ms": native["encode_ms"],
        "notes": [
            "Browser timing subtracts measured depth/cell capture only; scene-request disk capture remains included.",
            "Both use the captured scene/camera; dedicated combines compatible tiles. Setup/EM solve excluded from frame medians.",
            f"{len(rows)} frames are a bounded pilot, not a long-movie scaling result.",
        ],
    }
    result["median_speedup"] = (
        result["median_browser_excluding_post_capture_ms"]
        / result["median_dedicated_ms"]
    )
    if len(rows) > 1:
        result["warm_median_browser_ms"] = statistics.median(
            r["browser_excluding_post_capture_ms"] for r in rows[1:]
        )
        result["warm_median_dedicated_ms"] = statistics.median(
            r["dedicated_frame_ms"] for r in rows[1:]
        )
        result["warm_median_speedup"] = (
            result["warm_median_browser_ms"] / result["warm_median_dedicated_ms"]
        )
    (output / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compare-only", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not args.compare_only:
        asyncio.run(render(args.package, args.output, resume=args.resume))
    print(json.dumps(compare(args.package, args.output), indent=2))


if __name__ == "__main__":
    main()
