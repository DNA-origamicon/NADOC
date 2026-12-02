"""A zero-resultant, fixed-axis torque couple on the instantaneous driven geometry."""

import os
from pathlib import Path
import numpy as np


def couple_forces(positions, axis, torque, box=None):
    """Minimum-norm site forces with sum(F)=0 and sum(r cross F)=torque*axis.

    positions, box and torque must use a consistent unit system. Periodic groups
    are made whole relative to their first member; their extent must be < half box.
    The torque vector stays fixed in space, not attached to the deforming bundle.
    """
    positions = np.asarray(positions, dtype=float)
    axis = np.asarray(axis, dtype=float)
    if positions.ndim != 2 or positions.shape[1] != 3 or len(positions) < 3:
        raise ValueError(
            "Maintain torque needs at least three noncollinear driven sites."
        )
    if (
        not np.isfinite(positions).all()
        or not np.isfinite(axis).all()
        or not np.isfinite(torque)
    ):
        raise ValueError("Maintain torque requires finite coordinates and load.")
    norm = np.linalg.norm(axis)
    if not norm:
        raise ValueError("Maintain torque requires a nonzero axis.")
    relative = positions - positions[0]
    if box is not None:
        box = np.asarray(box, dtype=float)
        relative -= box * np.round(relative / box)
    r = relative - relative.mean(axis=0)
    inertia = np.eye(3) * np.sum(r * r) - r.T @ r
    trace = np.trace(inertia)
    if trace <= 0 or np.linalg.det(inertia) <= 1e-12 * trace**3:
        raise ValueError("Maintain torque: driven sites are collinear or degenerate.")
    return np.cross(np.linalg.solve(inertia, axis * (torque / norm)), r)


def engine_for(config, fallback, *, execution_target="local"):
    """Select only the explicitly installed balanced-torque build; no stock fallback."""
    tangent = (config or {}).get("torsion", {}).get("force_law") == "tangential"
    if not tangent and not (config or {}).get("torsion", {}).get("redistribute", False):
        return fallback
    if execution_target != "local":
        raise ValueError(
            "Maintain torque currently requires the local CPU/CUDA runner."
        )
    binary = Path(
        os.environ.get(
            "NADOC_OXDNA_TANGENTIAL_BIN" if tangent else "NADOC_OXDNA_TORQUE_BIN",
            str(
                Path.home()
                / (".local/share/nadoc/engines/oxdna/tangential-drive-v2/bin/oxDNA" if tangent else ".local/share/nadoc/engines/oxdna/balanced-torque-v1/bin/oxDNA")
            ),
        )
    ).expanduser()
    receipt = binary.parent.parent / "build-receipt.json"
    if not binary.is_file() or not os.access(binary, os.X_OK) or not receipt.is_file():
        raise ValueError(
            "Maintain torque needs the native balanced-torque engine. Build it with tools/oxdna_torque/build.py; see tools/oxdna_torque/README.md."
        )
    import hashlib
    import json

    metadata = json.loads(receipt.read_text())
    if (
        metadata.get("schema") != ("nadoc-tangential-drive-v2" if tangent else "nadoc-balanced-torque-v1")
        or metadata.get("binary_sha256")
        != hashlib.sha256(binary.read_bytes()).hexdigest()
    ):
        raise ValueError(
            "Balanced-torque engine receipt does not match its binary. Rebuild the engine."
        )
    libraries = metadata.get("libraries", {})
    if not libraries:
        raise ValueError(
            "Balanced-torque engine library receipt is missing. Rebuild the engine."
        )
    for name, expected in libraries.items():
        path = binary.parent.parent / "lib" / name
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError(
                "Balanced-torque engine library changed. Rebuild the engine."
            )
    return str(binary.resolve())


def record_engine(directory, binary, config):
    if not ((config or {}).get("torsion", {}).get("redistribute", False) or (config or {}).get("torsion", {}).get("force_law") == "tangential"):
        return
    import json

    source = Path(binary).parent.parent / "build-receipt.json"
    receipt = json.loads(source.read_text())
    receipt["executable"] = binary
    (directory / "balanced_torque_engine.json").write_text(
        json.dumps(receipt, indent=2)
    )
