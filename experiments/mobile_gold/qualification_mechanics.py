"""Current-build mechanics checks using native, independently replayed fixtures."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from experiments.mobile_gold.qualification_fixture import export, fixture
from experiments.mobile_gold.qualification_reference import (
    axes,
    minimum_image,
    numerical_wrenches,
    potential,
)
from experiments.mobile_gold.qualification_run import (
    engine_identity,
    read_configuration,
    run,
    trajectory,
)


def kick(source, target, *, initial=None, wrap=False, edge=True, precision="mixed"):
    model = json.loads((source / "mobile_gold.json").read_text())
    dt = 1e-5
    final, receipt = run(
        source,
        target,
        steps=1,
        dt=dt,
        initial=initial,
        wrap=wrap,
        zero_momenta=True,
        edge=edge,
        precision=precision,
        sample=1,
    )
    box, start = read_configuration(target / "conf.dat")
    f, t = numerical_wrenches(start, model, box)
    f2, t2 = numerical_wrenches(start, model, box, h=5e-6)
    np.testing.assert_allclose(f, f2, atol=2e-7, rtol=2e-6)
    np.testing.assert_allclose(t, t2, atol=2e-7, rtol=2e-6)
    masses = np.array([1.0] * model["dna_count"] + [c["mass"] for c in model["cores"]])
    inertias = np.array(
        [1.0] * model["dna_count"] + [c["inertia"] for c in model["cores"]]
    )
    observed_f = final[:, 9:12] * masses[:, None] / dt
    observed_t = (
        np.einsum("nij,nj->ni", axes(start), final[:, 12:15]) * inertias[:, None] / dt
    )
    np.testing.assert_allclose(observed_f, f, atol=5e-4, rtol=1e-4)
    np.testing.assert_allclose(observed_t, t, atol=5e-4, rtol=1e-4)
    np.testing.assert_allclose(observed_f.sum(axis=0), 0, atol=5e-4)
    lever = minimum_image(start[:, :3] - start[model["cores"][0]["index"], :3], box)
    net_torque = (np.cross(lever, observed_f) + observed_t).sum(axis=0)
    np.testing.assert_allclose(net_torque, 0, atol=5e-4)
    return {
        "case": target.name,
        "force_max_abs_error": float(np.max(abs(observed_f - f))),
        "torque_max_abs_error": float(np.max(abs(observed_t - t))),
        "force_reciprocity_error": float(np.linalg.norm(observed_f.sum(axis=0))),
        "total_torque_reciprocity_error": float(np.linalg.norm(net_torque)),
        "oracle_difference_step_error": float(
            max(np.max(abs(f - f2)), np.max(abs(t - t2)))
        ),
        "potential": float(potential(start, model, box)),
        "wall_s": receipt["wall_seconds"],
        "passed": True,
    }


def main(root):
    root.mkdir(exist_ok=False)
    identity = engine_identity()
    (root / "engine.json").write_text(json.dumps(identity, indent=2) + "\n")
    records = []

    def save():
        (root / "results.json").write_text(json.dumps(records, indent=2) + "\n")

    for name, rot, end in [
        ("identity", (0.0, 0.0, 0.0), "5p"),
        ("rotated", (0.73, -0.41, 1.13), "3p"),
    ]:
        source = root / (name + "-source")
        export(fixture(rotation=rot, end=end), source)
        for edge in (False, True):
            for precision in ("float", "mixed"):
                records.append(
                    kick(
                        source,
                        root / f"{name}-{edge}-{precision}",
                        edge=edge,
                        precision=precision,
                    )
                )
                save()
        records.append(kick(source, root / (name + "-periodic"), wrap=True))
        save()
    # DNA CM in the soft clearance layer but strictly outside the physical core.
    source = root / "identity-source"
    model = json.loads((source / "mobile_gold.json").read_text())
    _, rows = read_configuration(source / "conf.dat")
    cm = rows[0, :3]
    move = {
        "pivot": (cm * 0.8518).tolist(),
        "translation": (
            cm
            / np.linalg.norm(cm)
            * ((model["cores"][0]["radius"] + 0.2 / 0.8518) - np.linalg.norm(cm))
            * 0.8518
        ).tolist(),
        "rotation": Rotation.from_rotvec([0.37, -0.29, 0.51]).as_quat().tolist(),
    }
    contact = root / "contact-source"
    export(fixture(nucleotide_move=move), contact)
    records.append(kick(contact, root / "dna-contact"))
    save()
    # Core overlap comes only from a recorded native collision trajectory.
    collision = root / "collision-source"
    model2, rows2 = export(fixture(second_center=[10.1, 0.0, 0.0]), collision)
    velocities = np.zeros((3, 6))
    velocities[:, 0] = [1.0, 1.0, -1.0]
    final, _ = run(
        collision,
        root / "collision",
        steps=200,
        dt=0.001,
        velocity=velocities,
        sample=100,
    )
    overlap = sum(c["radius"] for c in model2["cores"]) - np.linalg.norm(
        final[1, :3] - final[2, :3]
    )
    if overlap <= 0:
        raise AssertionError("Collision did not exercise core/core exclusion")
    records.append(
        {
            **kick(
                collision,
                root / "core-contact",
                initial=root / "collision/last_conf.dat",
            ),
            "core_overlap_engine_units": float(overlap),
        }
    )
    save()
    # Restart and full-energy checks on the authored nonradial graft.
    for dt in (0.001, 0.002):
        directory = root / f"nve-{dt}"
        run(source, directory, steps=10000, dt=dt, sample=100)
        box, _ = read_configuration(directory / "conf.dat")
        _, frames = trajectory(directory / "trajectory.dat", 2)
        energy = potential(frames, model, box)
        for i, mass, inertia in [
            (0, 1.0, 1.0),
            (1, model["cores"][0]["mass"], model["cores"][0]["inertia"]),
        ]:
            energy += 0.5 * mass * np.sum(frames[:, i, 9:12] ** 2, axis=1)
            energy += 0.5 * inertia * np.sum(frames[:, i, 12:15] ** 2, axis=1)
        span = float(np.ptp(energy) / abs(np.mean(energy)))
        if span > 1e-3:
            raise AssertionError(f"NVE relative span {span} exceeds 1e-3")
        records.append(
            {"case": directory.name, "relative_full_energy_span": span, "passed": True}
        )
        save()
    full, _ = run(source, root / "restart-full", steps=200, dt=0.001)
    run(source, root / "restart-half", steps=100, dt=0.001)
    split, _ = run(
        source,
        root / "restart-split",
        steps=100,
        dt=0.001,
        initial=root / "restart-half/last_conf.dat",
    )
    np.testing.assert_allclose(full, split, atol=3e-6, rtol=3e-5)
    records.append(
        {
            "case": "restart",
            "max_abs_difference": float(np.max(abs(full - split))),
            "passed": True,
        }
    )
    save()
    if engine_identity() != identity:
        raise RuntimeError("Engine/source identity changed during mechanics campaign")
    print(json.dumps(records, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)
