"""Build the bounded-memory display skinning WASM asset; use just validate-safe."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    source = root / "native/surface_motion/motion.cpp"
    output = root / "frontend/public/surface-motion.wasm"
    with tempfile.TemporaryDirectory(prefix="motion-build-", dir=output.parent) as temp:
        binary = Path(temp) / output.name
        subprocess.run([sys.executable, "-m", "ziglang", "c++", "-target", "wasm32-freestanding",
                        "-nostdlib", "-fno-exceptions", "-fno-rtti", "-O3", "-ffp-contract=off",
                        "-Wl,--no-entry", "-Wl,--export=motion_bind", "-Wl,--export=motion_deform",
                        "-Wl,--export=__heap_base", "-Wl,--export-memory", "-Wl,--max-memory=268435456",
                        str(source), "-o", str(binary)], check=True, timeout=120)
        binary.replace(output)
    output.with_suffix(".wasm.json").write_text(json.dumps({"abi": 1, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "binary_sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "target": "wasm32"}, indent=2)+"\n")


if __name__ == "__main__":
    main()
