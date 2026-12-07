"""Decoder for isolated interpolation recipes; no production lookup integration."""

import numpy as np
from backend.core.atomistic import Atom, AtomisticModel
from backend.core.corner_seam_closure import ComponentClosure
from experiments.corner_endpoint_templates import EndpointCloud, compare_endpoints
from experiments.corner_lookup import tuples
from experiments.square_corner_units import seeded_vector

try:
    from corner_continuity_math import blend_parameters
except ModuleNotFoundError:
    from experiments.corner_continuity_math import blend_parameters


def decode(recipe, arrays):
    local = AtomisticModel(
        [Atom(**a) for a in recipe["atoms"]], [tuple(b) for b in recipe["bonds"]]
    )
    anchor = EndpointCloud(
        tuples(recipe["anchor_keys"]), np.array(recipe["anchor_xyz"])
    )
    placed = []
    for donor in recipe["donors"]:
        source = EndpointCloud(anchor.keys, arrays[donor["anchor"]])
        match = compare_endpoints(source, anchor)
        placed.append(arrays[donor["fit"]] @ match["rotation"] + match["translation"])
    fit = recipe["fit_ids"]
    for i, point in zip(fit, placed[0]):
        local.atoms[i].x, local.atoms[i].y, local.atoms[i].z = map(float, point)
    problem = ComponentClosure(local)
    desired = problem.original.copy()
    desired[fit] = placed[1]
    x = blend_parameters(
        problem, problem.x0, seeded_vector(problem, desired), recipe["fraction"]
    )
    xyz = problem.coordinates(x)[0][fit]
    canonical = EndpointCloud(anchor.keys, arrays[recipe["canonical_anchor"]])
    transform = compare_endpoints(anchor, canonical)
    return xyz @ transform["rotation"] + transform["translation"]
