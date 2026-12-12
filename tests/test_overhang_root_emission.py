"""Endpoint stamping reads exactly the independently emitted native atoms."""
from collections import defaultdict

import numpy as np
import pytest

from backend.core.models import Design
from backend.core.overhang_root_constraints import overhang_root_bond
from tests.plasmonic_input import PLASMONIC_PATH, read_plasmonic_input

pytestmark = pytest.mark.headless


def assert_native_endpoint_emission(native, design, kwargs):
    """Compare the sparse output with a full-context, full-strand native build."""
    scoped = native(design, **kwargs)
    keys = kwargs.get('_emit_nucleotide_keys')
    if keys is None:
        return scoped
    full_kwargs = {key: value for key, value in kwargs.items()
                   if key not in {'_emit_strand_ids', '_emit_nucleotide_keys'}}
    full = native(design, **full_kwargs)

    def address(atom):
        return (atom.strand_id, atom.helix_id, atom.bp_index, atom.direction,
                atom.copy_k, atom.name)

    expected = defaultdict(list)
    for atom in full.atoms:
        expected[address(atom)].append((atom.x, atom.y, atom.z))
    assert {(a.helix_id, a.bp_index, a.direction) for a in scoped.atoms} == keys
    assert {a.strand_id for a in scoped.atoms} == kwargs['_emit_strand_ids']
    assert len(scoped.atoms) < len(full.atoms)
    for atom in scoped.atoms:
        assert (atom.x, atom.y, atom.z) in expected[address(atom)]
    full_edges = {frozenset((address(full.atoms[a]), address(full.atoms[b])))
                  for a, b in full.bonds}
    assert all(frozenset((address(scoped.atoms[a]), address(scoped.atoms[b]))) in full_edges
               for a, b in scoped.bonds)
    return scoped


@pytest.mark.parametrize('fast', [True, False], ids=['viewer', 'export'])
@pytest.mark.parametrize('target', ['ovhg_h_XY_2_3_71_3p', 'ovhg_h_XY_2_3_7_3p'])
def test_plasmonic_root_stamps_only_complete_endpoint_residues(target, fast, monkeypatch):
    from backend.core import atomistic
    path = PLASMONIC_PATH
    raw = read_plasmonic_input(path)
    source = Design.model_validate_json(raw)
    native = atomistic.build_atomistic_model
    calls = []

    def observed(design, **kwargs):
        calls.append(kwargs.get('_emit_nucleotide_keys'))
        return assert_native_endpoint_emission(native, design, kwargs)

    monkeypatch.setattr(atomistic, 'build_atomistic_model', observed)
    actual = overhang_root_bond(source, target, fast_bridges=fast)
    assert len(calls) == 1 and len(calls[0]) == 2
    assert np.isfinite(actual.length_nm)
    assert path.read_bytes() == raw
