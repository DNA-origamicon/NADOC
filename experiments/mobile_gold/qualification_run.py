"""Bounded native runs derived from guarded sources, with exact input hashes."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time

import numpy as np

from backend.core.oxdna_protocol import OxdnaStageSpec, render_stage_input
from backend.physics.oxdna_mobile_gold import find_mobile_gold_oxdna


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def engine_identity():
    found = find_mobile_gold_oxdna()
    if found is None:
        raise RuntimeError("Installed DNA2GOLD CUDA engine is required")
    binary = Path(found).resolve()
    linked = subprocess.check_output(["ldd", str(binary)], text=True)
    lib = next(
        line.split("=>")[1].strip().split()[0]
        for line in linked.splitlines()
        if "liboxdna_common.so =>" in line
    )
    source = binary.parents[2] / "source"
    files = {str(binary): sha(binary), lib: sha(lib)}
    for local, target in [
        ("MobileGold.h", "Interactions"),
        ("mobile_gold.cuh", "CUDA/Interactions"),
        ("gold_dynamics.cuh", "CUDA/cuda_utils"),
    ]:
        repo = Path("tools/oxdna_mobile_gold") / local
        installed = source / "src" / target / local
        if sha(repo) != sha(installed):
            raise ValueError(f"Installed gold source differs: {local}")
    for path in sorted((source / "src").rglob("*")):
        if path.suffix in {".cpp", ".cu", ".cuh", ".h"}:
            files[str(path)] = sha(path)
    return {
        "binary": str(binary),
        "sha256": files,
        "source_commit": subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
        ).strip(),
        "gpu": subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            text=True,
        ).strip(),
    }


def read_configuration(path):
    lines = Path(path).read_text().splitlines()
    return np.array([float(x) for x in lines[1].split("=")[1].split()]), np.loadtxt(
        path, skiprows=3, ndmin=2
    )


def trajectory(path, n):
    lines = Path(path).read_text().splitlines()
    if len(lines) % (n + 3):
        raise ValueError("Incomplete native trajectory")
    frames, steps = [], []
    for start in range(0, len(lines), n + 3):
        steps.append(int(lines[start].split("=")[1]))
        frames.append(
            [
                [float(x) for x in line.split()]
                for line in lines[start + 3 : start + n + 3]
            ]
        )
    frames = np.asarray(frames)
    if not len(frames) or frames.shape[1:] != (n, 15) or not np.isfinite(frames).all():
        raise ValueError("Invalid native particle census/momenta/coordinates")
    if np.any(np.diff(steps) <= 0):
        raise ValueError("Unordered trajectory")
    a, c = frames[..., 3:6], frames[..., 6:9]
    if (
        np.max(abs(np.linalg.norm(a, axis=-1) - 1)) > 2e-5
        or np.max(abs(np.linalg.norm(c, axis=-1) - 1)) > 2e-5
        or np.max(abs(np.sum(a * c, axis=-1))) > 2e-5
    ):
        raise ValueError("Invalid rigid-body orientation frame")
    return np.asarray(steps), frames


def run(
    source,
    destination,
    *,
    steps,
    dt,
    seed=123,
    thermostat="no",
    initial=None,
    wrap=False,
    zero_momenta=False,
    velocity=None,
    edge=True,
    precision="mixed",
    sample=100,
):
    source, destination = Path(source), Path(destination)
    if shutil.disk_usage(destination.parent).free < 1024**3:
        raise RuntimeError("Native campaign requires 1 GiB free headroom")
    destination.mkdir(exist_ok=False)
    for name in ("topology.top", "mobile_gold.dat", "mobile_gold.json"):
        shutil.copyfile(source / name, destination / name)
    origin = Path(initial) if initial else source / "conf.dat"
    box, rows = read_configuration(origin)
    transforms = []
    if wrap:
        rows[:, :3] %= box
        transforms.append(
            "Periodic representative x -> x modulo box; identical physical state"
        )
    if zero_momenta:
        rows[:, 9:15] = 0
        transforms.append(
            "Initialize all velocities/angular velocities to zero for force kick"
        )
    if velocity is not None:
        rows[:, 9:15] = np.asarray(velocity)
        transforms.append(
            {
                "initialize_velocities_and_body_angular_velocities": rows[
                    :, 9:15
                ].tolist()
            }
        )
    if transforms:
        (destination / "conf.dat").write_text(
            "t = 0\nb = "
            + " ".join(map(str, box))
            + "\nE = 0 0 0\n"
            + "\n".join(" ".join(f"{x:.15g}" for x in row) for row in rows)
            + "\n"
        )
    else:
        shutil.copyfile(origin, destination / "conf.dat")
    spec = OxdnaStageSpec(
        destination.name,
        "production",
        "MD",
        steps,
        "CUDA",
        dt=dt,
        temperature="300K",
        thermostat=thermostat,
        diff_coeff=2.5,
        refresh_vel=False,
        interaction="DNA2GOLD",
        gold_file="mobile_gold.dat",
        seed=seed,
        print_conf_interval_override=sample,
        print_energy_every_override=max(100, sample),
    )
    text = render_stage_input(spec, "topology.top", "conf.dat")
    text = text.replace("use_edge = true", f"use_edge = {str(edge).lower()}")
    text = text.replace("backend_precision = mixed", f"backend_precision = {precision}")
    (destination / "input").write_text(text + "\ntrajectory_print_momenta = true\n")
    record = {
        "source_part": str((source / "source.nadoc").resolve()),
        "source_part_sha256": sha(source / "source.nadoc"),
        "parent_configuration": str(origin.resolve()),
        "parent_configuration_sha256": sha(origin),
        "simulation_initialization": transforms,
        "stage": asdict(spec),
        "edge": edge,
        "precision": precision,
        "inputs": {
            name: sha(destination / name)
            for name in (
                "input",
                "conf.dat",
                "topology.top",
                "mobile_gold.dat",
                "mobile_gold.json",
            )
        },
    }
    # Sequence parameters are an absolute external dependency in rendered inputs.
    for line in text.splitlines():
        if line.startswith("seq_dep_file = "):
            path = Path(line.split(" = ", 1)[1])
            record["sequence_parameters"] = {"path": str(path), "sha256": sha(path)}
    (destination / "run_receipt.json").write_text(json.dumps(record, indent=2) + "\n")
    start = time.monotonic()
    with (destination / "run.log").open("w") as log:
        result = subprocess.run(
            [find_mobile_gold_oxdna(), "input"],
            cwd=destination,
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=1800,
        )
    record.update(returncode=result.returncode, wall_seconds=time.monotonic() - start)
    (destination / "run_receipt.json").write_text(json.dumps(record, indent=2) + "\n")
    if result.returncode:
        raise RuntimeError((destination / "run.log").read_text()[-3000:])
    _, final = read_configuration(destination / "last_conf.dat")
    if not np.isfinite(final).all() or final.shape != rows.shape:
        raise ValueError("Invalid native final configuration")
    return final, record
