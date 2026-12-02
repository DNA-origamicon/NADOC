"""Independent scalar potential, finite differences and Boltzmann quadrature.

The oracle has one DNA rigid body and one spherical core. Its configurational
measure is r^2 dr dc dv: graft distance, graft-normal cosine, and the cosine of
the backbone-offset vector relative to the backbone position from the core.
All omitted rotational measures are constants, not orientational restraints.
"""

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.spatial.transform import Rotation

LENGTH_NM = 0.8518
BACK = np.array([-0.34, 0.3408, 0.0])


def axes(rows):
    a, c = rows[..., 3:6], rows[..., 6:9]
    return np.stack((a, np.cross(c, a), c), axis=-1)


def minimum_image(delta, box):
    return delta - np.rint(delta / box) * box


def potential(rows, model, box):
    """Gold potential only; exactly complete for one DNA nucleotide + cores."""
    if model.get("coating"):
        raise ValueError("This qualification oracle excludes coatings")
    rows = np.asarray(rows)
    q = axes(rows)
    energy = np.zeros(rows.shape[:-2])
    clearance = model["clearance_nm"] / LENGTH_NM
    kex = model["exclusion_k"]
    for core in model["cores"]:
        for i in range(model["dna_count"]):
            d = minimum_image(rows[..., i, :3] - rows[..., core["index"], :3], box)
            overlap = np.maximum(
                core["radius"] + clearance - np.linalg.norm(d, axis=-1), 0
            )
            energy += 0.5 * kex * overlap**2
    for j, core in enumerate(model["cores"]):
        for other in model["cores"][:j]:
            d = minimum_image(
                rows[..., core["index"], :3] - rows[..., other["index"], :3], box
            )
            overlap = np.maximum(
                core["radius"] + other["radius"] - np.linalg.norm(d, axis=-1), 0
            )
            energy += 0.5 * kex * overlap**2
    for graft in model["grafts"]:
        i = graft["dna"]
        ci = model["cores"][graft["core"]]["index"]
        d = minimum_image(rows[..., i, :3] - rows[..., ci, :3], box)
        d = d + q[..., i, :, :] @ BACK - q[..., ci, :, :] @ np.asarray(graft["site"])
        energy += 0.5 * graft["k"] * (np.linalg.norm(d, axis=-1) - graft["length"]) ** 2
    return energy


def numerical_wrenches(rows, model, box, h=1e-5):
    """Central differences of energy, rotation about each body's CM in lab axes."""
    force, torque = np.zeros((len(rows), 3)), np.zeros((len(rows), 3))
    for i in range(len(rows)):
        for axis in range(3):
            plus, minus = rows.copy(), rows.copy()
            plus[i, axis] += h
            minus[i, axis] -= h
            force[i, axis] = -(
                potential(plus, model, box) - potential(minus, model, box)
            ) / (2 * h)
            values = []
            for sign in (1, -1):
                perturbed = rows.copy()
                rot = Rotation.from_rotvec(sign * h * np.eye(3)[axis]).as_matrix()
                perturbed[i, 3:6] = rot @ rows[i, 3:6]
                perturbed[i, 6:9] = rot @ rows[i, 6:9]
                values.append(potential(perturbed, model, box))
            torque[i, axis] = -(values[0] - values[1]) / (2 * h)
    return force, torque


def observables(rows, model, box):
    graft, core = model["grafts"][0], model["cores"][0]
    q = axes(rows)
    i, ci = graft["dna"], core["index"]
    cm = minimum_image(rows[..., i, :3] - rows[..., ci, :3], box)
    b = q[..., i, :, :] @ BACK
    arm = q[..., ci, :, :] @ np.asarray(graft["site"])
    bond = cm + b - arm
    r = np.linalg.norm(bond, axis=-1)
    w = cm + b
    return {
        "r": r,
        "c": np.sum(bond * arm, axis=-1) / (r * np.linalg.norm(arm, axis=-1)),
        "v": np.sum(b * w, axis=-1)
        / (np.linalg.norm(BACK) * np.linalg.norm(w, axis=-1)),
        "penetration": np.maximum(core["radius"] - np.linalg.norm(cm, axis=-1), 0),
    }


def boltzmann(model, temperature=0.1, order=100):
    """Deterministic 3D quadrature, including soft exclusion (not hard clipping)."""
    if (
        model.get("coating")
        or model["dna_count"] != 1
        or len(model["cores"]) != 1
        or len(model["grafts"]) != 1
    ):
        raise ValueError(
            "Boltzmann oracle requires one nucleotide and one grafted core"
        )
    g, core = model["grafts"][0], model["cores"][0]
    x, wx = leggauss(order)
    upper = g["length"] + 10 * np.sqrt(temperature / g["k"])
    r = ((x + 1) * upper / 2)[:, None, None]
    c, v = x[None, :, None], x[None, None, :]
    site, b = np.linalg.norm(g["site"]), np.linalg.norm(BACK)
    w = np.sqrt(site**2 + r * r + 2 * site * r * c)
    distance = np.sqrt(w * w + b * b - 2 * w * b * v)
    overlap = np.maximum(
        core["radius"] + model["clearance_nm"] / LENGTH_NM - distance, 0
    )
    energy = (
        0.5 * g["k"] * (r - g["length"]) ** 2 + 0.5 * model["exclusion_k"] * overlap**2
    )
    weight = (
        r
        * r
        * np.exp(-energy / temperature)
        * (wx * upper / 2)[:, None, None]
        * wx[None, :, None]
        * wx[None, None, :]
    )
    weight /= weight.sum()
    result = {}
    for name, values in {
        "r": r,
        "c": c,
        "v": v,
        "penetration": np.maximum(core["radius"] - distance, 0),
    }.items():
        values = np.broadcast_to(values, weight.shape)
        result[name] = {
            "mean": float(np.sum(weight * values)),
            "second": float(np.sum(weight * values**2)),
        }
        if name != "penetration":
            grid = np.linspace(0, upper, 31) if name == "r" else np.linspace(-1, 1, 31)
            result[name]["cdf_grid"] = grid.tolist()
            axis = {"r": 0, "c": 1, "v": 2}[name]
            marginal = weight.sum(axis=tuple(i for i in range(3) if i != axis))
            nodes = ((x + 1) * upper / 2) if name == "r" else x
            cdf = np.cumsum(marginal) - marginal / 2
            result[name]["cdf"] = np.clip(
                np.interp(grid, nodes, cdf, left=0, right=1), 0, 1
            ).tolist()
    return result


def kinetic_ratios(rows, model, temperature=0.1):
    result = {}
    for label, i, mass, inertia in [
        ("dna", 0, 1, 1),
        *[
            (f"core{j}", c["index"], c["mass"], c["inertia"])
            for j, c in enumerate(model["cores"])
        ],
    ]:
        result[label + "_translation"] = (
            mass * np.mean(rows[..., i, 9:12] ** 2, axis=-1) / temperature
        )
        result[label + "_rotation"] = (
            inertia * np.mean(rows[..., i, 12:15] ** 2, axis=-1) / temperature
        )
    return result
