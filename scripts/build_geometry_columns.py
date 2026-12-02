"""Build the optional geometry transport accelerator for this Python runtime.

Run under scripts/validation_guard.sh. The browser's backend uses this too.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sysconfig
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    source = root / "native/desktop/geometry_columns.cpp"
    output = root / "backend/core" / ("_geometry_columns_native" + sysconfig.get_config_var("EXT_SUFFIX"))
    with tempfile.TemporaryDirectory(prefix="geometry-columns-", dir=output.parent) as scratch:
        candidate = Path(scratch) / output.name
        compiler = os.environ.get("NADOC_CXX", "/usr/bin/g++" if Path("/usr/bin/g++").exists() else "c++")
        subprocess.run([*shlex.split(compiler), "-O3", "-std=c++17",
                        "-fPIC", "-shared", "-I" + sysconfig.get_path("include"),
                        str(source), "-o", str(candidate)], check=True)
        candidate.replace(output)
    print(json.dumps({"output": str(output), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                      "binary_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
