"""Build an isolated native CPU/CUDA balanced-torque engine; never replace current."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def patch(source):
    def edit(relative, old, new):
        p = source / relative
        s = p.read_text()
        if s.count(old) != 1:
            raise ValueError(f"Unsupported upstream context: {relative}: {old}")
        p.write_text(s.replace(old, new))

    shutil.copy2(HERE / "BalancedTorque.h", source / "src/Forces/BalancedTorque.h")
    edit(
        "src/Forces/ForceFactory.cpp",
        '#include "COMForce.h"',
        '#include "COMForce.h"\n#include "BalancedTorque.h"',
    )
    edit(
        "src/Forces/ForceFactory.cpp",
        'else if(type_str.compare("sawtooth")',
        'else if(type_str.compare("balanced_torque") == 0) extF = std::make_shared<BalancedTorque>();\n\telse if(type_str.compare("sawtooth")',
    )
    edit(
        "src/CUDA/Forces/forces_defs.cuh",
        "union CUDA_trap {",
        (HERE / "cuda_defs.inc").read_text()
        + "\nunion CUDA_trap {\n    balanced_torque balancedtorque;",
    )
    edit(
        "src/CUDA/Backends/MD_CUDABackend.cu",
        "else if(force_type == typeid(MutualTrap)) {",
        "else if(force_type == typeid(BalancedTorque)) {\n                    init_BalancedTorque_from_CPU(&cuda_force->balancedtorque, (BalancedTorque *)p->ext_forces[j], first_time);\n                }\n                else if(force_type == typeid(MutualTrap)) {",
    )
    edit(
        "src/CUDA/Backends/CUDA_MD.cuh",
        "case CUDA_COM_FORCE: {",
        (HERE / "cuda_force.inc").read_text() + "\n            case CUDA_COM_FORCE: {",
    )


def build(source, destination, arch):
    source = source.resolve()
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    snapshot = destination / "source"
    shutil.copytree(
        source, snapshot, ignore=shutil.ignore_patterns(".git", "build*", "__pycache__")
    )
    patch(snapshot)
    b = destination / "build"
    subprocess.run(
        [
            "cmake",
            "-S",
            str(snapshot),
            "-B",
            str(b),
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_BUILD_WITH_INSTALL_RPATH=ON",
            "-DCMAKE_INSTALL_RPATH=$ORIGIN/../lib",
            "-DPython=OFF",
            "-DCUDA=ON",
            "-DCUDA_COMMON_ARCH=OFF",
            f"-DCMAKE_CUDA_ARCHITECTURES={arch}",
        ],
        check=True,
    )
    subprocess.run(["cmake", "--build", str(b), "--target", "oxDNA", "-j1"], check=True)
    (destination / "bin").mkdir()
    (destination / "lib").mkdir()
    shutil.copy2(b / "bin/oxDNA", destination / "bin/oxDNA")
    for p in (b / "src").glob("*.so*"):
        shutil.copy2(p, destination / "lib" / p.name)
    (destination / "physics-corrections").write_text("v3\n")
    receipt = {
        "schema": "nadoc-tangential-drive-v2",
        "source": str(source),
        "sources": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in HERE.iterdir()
            if p.is_file()
        },
        "binary_sha256": hashlib.sha256(
            (destination / "bin/oxDNA").read_bytes()
        ).hexdigest(),
        "libraries": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (destination / "lib").glob("*.so*")
        },
    }
    (destination / "build-receipt.json").write_text(json.dumps(receipt, indent=2))
    print(destination / "bin/oxDNA")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument(
        "--destination",
        type=Path,
        default=Path.home() / ".local/share/nadoc/engines/oxdna/tangential-drive-v2",
    )
    p.add_argument("--arch", default="86")
    a = p.parse_args()
    build(a.source, a.destination, a.arch)
