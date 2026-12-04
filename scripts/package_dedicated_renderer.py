"""Ship the native local movie runtime without frontend, workspace or credentials."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile

from scripts.package_em_renderer import FILES, ROOT


def bundle(destination):
    names = set(FILES)
    names.update(
        f"backend/rendering/{name}.py"
        for name in (
            "dedicated_renderer",
            "dedicated_gpu",
            "dedicated_package",
            "dedicated_stream",
            "dedicated_tiles",
            "optix_service",
            "optix_worker",
            "optix_resources",
            "optix_progress",
            "optix_emitters",
            "optix_sampling",
            "optix_pixels",
            "optix_buffers",
            "optix_mesh",
            "optix_frame_state",
            "optix_volumes",
            "optix_volume_instances",
            "optix_volume_nodes",
            "optix_volume_updates",
            "package_codec",
            "package_convert",
            "em_voxelize",
        )
    )
    names.update(
        (
            "native/dedicated_renderer/README.md",
            "native/dedicated_renderer/requirements.txt",
            "native/dedicated_renderer/THREE_LICENSE.txt",
            "scripts/setup_optix_renderer.py",
            "scripts/benchmark_dedicated_renderer.py",
        )
    )
    contents = {}
    for name in sorted(names):
        path = ROOT / name
        if path.resolve() != path or path.is_symlink():
            raise ValueError("Symlink runtime source")
        contents[name] = path.read_bytes()
    receipt = {name: hashlib.sha256(raw).hexdigest() for name, raw in contents.items()}
    contents["runtime-manifest.json"] = json.dumps(
        {"format": "nadoc-dedicated-runtime-v1", "files": receipt}, indent=2
    ).encode()
    with (
        Path(destination).open("xb") as stream,
        tarfile.open(fileobj=stream, mode="w:gz") as archive,
    ):
        for name, raw in contents.items():
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(raw))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    bundle(parser.parse_args().destination)
