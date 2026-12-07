"""Numerical intersection fixtures, not authored NADOC structures."""

from types import SimpleNamespace
import numpy as np
from backend.core import ring_piercing
from experiments.corner_incremental_piercing import IncrementalPiercing


def fixture():
    names = list(ring_piercing.SUGAR_RING) + ["X", "X"]
    points = np.zeros((5001, 3))
    points[:, 0] = 50 + np.arange(len(points))
    theta = np.arange(5) * 2 * np.pi / 5
    points[:5] = np.column_stack(
        [0.2 * np.cos(theta), 0.2 * np.sin(theta), np.zeros(5)]
    )
    points[5:7] = [[2, 0, -0.3], [2, 0, 0.3]]
    atoms = []
    for i, p in enumerate(points):
        atoms.append(
            SimpleNamespace(
                name=names[i] if i < 7 else "X",
                x=p[0],
                y=p[1],
                z=p[2],
                strand_id="test",
                helix_id="test",
                bp_index=0 if i < 5 else i,
                direction="FORWARD",
                crossover_id=None,
                extra_base_k=None,
                copy_k=None,
                extension_id=None,
                ext_k=None,
                chain_id="A",
                seq_num=1 if i < 5 else i,
                residue="TEST",
            )
        )
    return SimpleNamespace(
        atoms=atoms, bonds=[(i, (i + 1) % 5) for i in range(5)] + [(5, 6)]
    ), points


def test_exact_changed_bonds_changed_rings_and_restored_geometry():
    model, base = fixture()

    # SimpleNamespace is not weakref-able; the real model is.
    class Model:
        pass

    real = Model()
    real.atoms = model.atoms
    real.bonds = model.bonds
    delta = IncrementalPiercing(ring_piercing)
    variants = [base.copy()]
    moved_bond = base.copy()
    moved_bond[5:7, 0] = 0
    variants.append(moved_bond)
    moved_ring = base.copy()
    moved_ring[:5, 0] += 2
    variants.append(moved_ring)
    variants.extend([base.copy(), moved_bond.copy()])
    verdicts = []
    for xyz in variants:
        expected = ring_piercing.model_piercings(real, positions=xyz, max_report=100000)
        actual = delta(real, positions=xyz, max_report=100000)
        assert actual == expected
        assert delta(real, positions=xyz, max_report=1) == expected[:1]
        verdicts.append(bool(actual))
    assert verdicts == [False, True, True, False, True]


def test_unchanged_existing_piercing_is_retained():
    model, base = fixture()

    class Model:
        pass

    real = Model()
    real.atoms = model.atoms
    real.bonds = model.bonds
    base[5:7, 0] = 0
    delta = IncrementalPiercing(ring_piercing)
    expected = ring_piercing.model_piercings(real, positions=base)
    assert expected and delta(real, positions=base) == expected
    changed = base.copy()
    changed[-1, 0] += 1
    assert delta(real, positions=changed) == expected


def test_incremental_contacts_match_native_order_and_exclusions():
    from experiments.corner_prepared_audit import DeltaContacts
    from backend.core.corner_seam_clashes import find_clashes

    rng = np.random.default_rng(47)
    base = rng.normal(0, 0.2, (120, 3))
    model = SimpleNamespace(bonds=[(i, i + 1) for i in range(119)])
    delta = DeltaContacts(model, base)
    for ids in ([], [3], [3, 40, 95], list(range(40)), []):
        xyz = base.copy()
        if ids:
            xyz[ids] += rng.normal(0, 0.1, (len(ids), 3))
        assert delta.measure(xyz) == find_clashes(
            xyz, np.ones(len(xyz), bool), model.bonds, 0.08, 100000
        )


def test_scalar_model_copy_matches_deepcopy_and_owns_mutable_state():
    from dataclasses import asdict
    from copy import deepcopy
    from backend.core.atomistic import Atom, AtomisticModel
    from experiments.corner_execution_helpers import copy_model

    atom = Atom(
        serial=0,
        name="P",
        element="P",
        residue="DA",
        chain_id="A",
        seq_num=1,
        x=1.0,
        y=2.0,
        z=3.0,
        strand_id="s",
        helix_id="h",
        bp_index=0,
        direction="FORWARD",
    )
    model = AtomisticModel([atom], [], ["test"])
    clone = copy_model(model)
    assert asdict(clone) == asdict(deepcopy(model))
    clone.atoms[0].x = 4
    clone.warnings.append("changed")
    clone.bonds.append((0, 0))
    assert model.atoms[0].x == 1 and model.warnings == ["test"] and not model.bonds
    atom.aux_helix_id = ["unexpected mutable value"]
    clone = copy_model(model)
    clone.atoms[0].aux_helix_id.append("new")
    assert atom.aux_helix_id == ["unexpected mutable value"]


def test_coordinate_cache_updates_atom_fields_and_does_not_alias_callers():
    from backend.core.atomistic import Atom, AtomisticModel
    from experiments.corner_execution_helpers import setxyz, coordinates

    atom = Atom(
        serial=0,
        name="P",
        element="P",
        residue="DA",
        chain_id="A",
        seq_num=1,
        x=1.0,
        y=2.0,
        z=3.0,
        strand_id="s",
        helix_id="h",
        bp_index=0,
        direction="FORWARD",
    )
    model = AtomisticModel([atom], [])
    xyz = np.array([[0.0, 2.0, 3.0]])
    setxyz(model, xyz)
    xyz[0, 1] = 100
    np.testing.assert_array_equal(coordinates(model), [[0, 2, 3]])
    update = np.array([[-0.0, 2.0, 4.0]])
    setxyz(model, update)
    assert np.signbit(model.atoms[0].x) and model.atoms[0].z == 4
    output = coordinates(model)
    output[0, 2] = 99
    np.testing.assert_array_equal(coordinates(model), update)
