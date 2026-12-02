"""Carrier indexing preserves ownership, linker chemistry and idempotence."""
from dataclasses import asdict
import pytest
from backend.core.models import Design, Nanoparticle
from backend.core.nanoparticle import build_thiol_conjugation
from backend.core.atomistic import build_atomistic_model
from backend.core.nanoparticle_atomistic import append_nanoparticle_linkers

pytestmark = pytest.mark.headless


def test_linker_index_preserves_two_carriers_and_does_not_mutate_input():
    particle = Nanoparticle(diameter_nm=10)
    owner, helices, strands = build_thiol_conjugation(
        particle, scheme='direct_thiol', sequence='ACTG', count=2)
    bare = Design(helices=helices, strands=strands)
    design = bare.copy_with(nanoparticles=[particle], nanoparticle_conjugations=[owner])
    model = build_atomistic_model(bare, fast_bridges=True)
    before = asdict(model)
    result = append_nanoparticle_linkers(model, design)
    assert asdict(model) == before
    assert len(result.atoms) == len(model.atoms) + 16
    assert len(result.bonds) == len(model.bonds) + 16
    for strand in strands:
        sulfur = [a for a in result.atoms if a.strand_id == strand.id and a.name == 'SNP']
        assert len(sulfur) == 1
    assert asdict(append_nanoparticle_linkers(result, design)) == asdict(result)
    # Repeated records cannot append a second linker after the index was made.
    repeated = owner.model_copy(update={'surface_strands': owner.surface_strands * 2})
    duplicate = design.copy_with(nanoparticle_conjugations=[repeated])
    assert asdict(append_nanoparticle_linkers(model, duplicate)) == asdict(result)
