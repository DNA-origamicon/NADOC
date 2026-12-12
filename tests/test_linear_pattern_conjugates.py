"""Native conjugated particle patterns retain independent graft ownership."""
import numpy as np
import pytest

from backend.api.part_proof_commands import execute, dependencies
from backend.core.design_geometry import fitting_geometry
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from tests.test_part_pending_np_connections import native_prefix as prefix_fixture, append, seed
from tests.test_group_organization_history import _poison

native_prefix = prefix_fixture


def test_conjugate_pattern_owns_distinct_grafts_groups_and_replays(native_prefix):
    source = native_prefix
    before = source.model_dump_json()
    params = dict(_proof_version=1, history_seed=seed(900), instances=3,
                  spacing=25, direction='X', nanoparticle_ids=['gold'])
    result = append(source, 'linear-pattern', params, 'pattern-grafts')
    assert source.model_dump_json() == before
    assert result.model_dump_json() == append(source, 'linear-pattern', params, 'pattern-grafts').model_dump_json()
    with pytest.raises(ValueError, match='Select the overhang itself'):
        execute('linear-pattern', source, {**params, 'nanoparticle_ids': [],
            'strand_ids': [source.nanoparticle_conjugations[0].surface_strands[0].strand_id]})
    assert len(result.nanoparticles) == len(result.nanoparticle_conjugations) == 3
    source_owner = source.nanoparticle_conjugations[0]
    original_geometry = fitting_geometry(source)
    geometry = fitting_geometry(result)
    owned = set()
    groups = []
    for i, owner in enumerate(result.nanoparticle_conjugations):
        assert owner.nanoparticle_id == result.nanoparticles[i].id
        assert owner.sequence == source_owner.sequence
        assert len(owner.surface_strands) == 2
        sids = {r.strand_id for r in owner.surface_strands}
        assert not owned.intersection(sids)
        owned.update(sids)
        group = next(g for g in result.staple_groups if set(g.strand_ids) == sids)
        groups.append(group)
        for original, record in zip(source_owner.surface_strands, owner.surface_strands):
            assert record.bound_overhang_id is None
            strand = next(s for s in result.strands if s.id == record.strand_id)
            assert strand.sequence == owner.sequence
            assert all(d.helix_id == record.helix_id for d in strand.domains)
            endpoint = next(o for o in result.overhangs if o.id == record.overhang_id)
            assert endpoint.strand_id == record.strand_id and endpoint.auxiliary_endpoint
            a = [n['backbone_position'] for n in original_geometry if n['strand_id'] == original.strand_id]
            b = [n['backbone_position'] for n in geometry if n['strand_id'] == record.strand_id]
            assert np.allclose(b, np.array(a) + [25*i, 0, 0])
    assert len({g.id for g in groups}) == len({g.name for g in groups}) == 3
    reopened = Design.model_validate_json(result.model_dump_json())
    assert assess_part_history(_poison(reopened), execute=execute, dependencies=dependencies)['status'] == 'verified'
