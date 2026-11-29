"""Numeric template transforms; no authored or published structures."""
import gzip
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from experiments.square_corner_units import align_points, seeded_vector


def test_alignment_recovers_rigid_frame_without_reflection():
    rng = np.random.default_rng(81)
    source = rng.normal(size=(30, 3))
    expected = Rotation.from_rotvec([.4, -.2, .3]).as_matrix()
    target = source @ expected + [4, -2, 1]
    rotation, offset = align_points(source, target)
    np.testing.assert_allclose(source @ rotation + offset, target, atol=1e-13)
    assert np.linalg.det(rotation) > .999999
    reflected = source.copy(); reflected[:, 0] *= -1
    rotation, _ = align_points(source, reflected)
    assert np.linalg.det(rotation) > .999999


def test_seed_roundtrip_preserves_fixed_atoms_and_input_model():
    from backend.core.atomistic import Atom, AtomisticModel
    from backend.core.corner_seam_closure import ComponentClosure
    path = Path(__file__).parents[1] / 'frontend/src/ui/geometry_review_data/corner-closure.json.gz'
    with gzip.open(path, 'rt') as stream:
        fixture = json.load(stream)['controls']['hc2']['candidate']
    atoms = [Atom(**row) for row in fixture['atoms']]
    seam = next(a.crossover_id for a in atoms if a.crossover_id)
    seam_ids = {a.serial for a in atoms if a.crossover_id == seam}
    adjacent = {i for edge in fixture['bonds'] if seam_ids.intersection(edge) for i in edge}
    residues = {(atoms[i].helix_id, atoms[i].bp_index, atoms[i].direction)
                for i in adjacent if atoms[i].crossover_id is None}
    ids = [a.serial for a in atoms if a.crossover_id == seam or
           (a.crossover_id is None and (a.helix_id, a.bp_index, a.direction) in residues)]
    remap = {serial:i for i, serial in enumerate(ids)}
    model = AtomisticModel(atoms=[replace(atoms[i], serial=remap[i]) for i in ids],
        bonds=[(remap[i],remap[j]) for i,j in fixture['bonds'] if i in remap and j in remap])
    original = np.array([[a.x,a.y,a.z] for a in model.atoms])
    problem = ComponentClosure(model)
    vector = problem.x0 + np.random.default_rng(123).normal(0,.03,len(problem.x0))
    desired, _ = problem.coordinates(vector)
    seed = seeded_vector(problem, desired)
    reconstructed, _ = problem.coordinates(seed)
    np.testing.assert_allclose(reconstructed, desired, atol=1e-12)
    np.testing.assert_array_equal([[a.x,a.y,a.z] for a in model.atoms], original)
