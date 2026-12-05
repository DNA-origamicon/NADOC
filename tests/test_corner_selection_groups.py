"""Complete exact-base layers are valid Corner inputs; encompassing groups survive."""
import numpy as np
import pytest

from backend.api import crud, headless_build as hb, state
from backend.api.part_corner_commands import CornerCommand, build, preflight
from backend.api.routes_clusters import AddClusterBody, add_cluster
from backend.api.routes_corner import CreateCornerRequest, create_corner
from backend.core.cluster_bases import occupied_keys, base_key
from backend.core.deformation import deformed_nucleotide_arrays
from backend.core.models import Design, LatticeType
from tests.test_geometry_group_history import _verified


@pytest.fixture
def layers():
    with hb.scratch_session(LatticeType.SQUARE):
        hb.create_bundle([[r, c] for r in range(2) for c in range(3)], 96, lattice=LatticeType.SQUARE)
        source = state.get_or_404()
        for row in range(2):
            ids = [h.id for h in source.helices if h.grid_pos[0] == row]
            bases = [dict(helix_id=h, bp_index=bp, direction=d, copy_k=k)
                     for h, bp, d, k in occupied_keys(source) if h in ids]
            add_cluster(AddClusterBody(name=f'Layer {row + 1}', helix_ids=ids, base_ids=bases))
        yield state.get_or_404().model_copy(deep=True)


@pytest.mark.parametrize('layer', ['Layer 1', 'Layer 2'])
def test_complete_base_layer_corner_preserves_other_layer_and_parent(layers, layer):
    owner = next(c for c in layers.cluster_transforms if c.name == layer)
    parent = next(c for c in layers.cluster_transforms if c.is_default)
    other = next(c for c in layers.cluster_transforms if not c.is_default and c.id != owner.id)
    original = layers.model_dump_json()
    before = {h.id: deformed_nucleotide_arrays(h, layers)['positions'] for h in layers.helices if h.id in other.helix_ids}
    args = dict(cluster_id=owner.id, position_bp=48, angle_deg=90, direction_deg=0)
    guide, _ = preflight(layers, args)
    assert {c['helix_id'] for c in guide['cuts']} == set(owner.helix_ids)
    create_corner(CreateCornerRequest(**args, expected_design_id=layers.id, expected_revision=state.revision()))
    made = state.get_or_404()
    assert made.feature_log[-1].params['_proof_version'] == 4
    by_id = {c.id: c for c in made.cluster_transforms}
    assert by_id[other.id] == other
    assert set(by_id[parent.id].helix_ids) == {h.id for h in made.helices}
    assert set(by_id[owner.id].helix_ids) < set(by_id[parent.id].helix_ids)
    assert len(by_id[owner.id].helix_ids) == 6
    expected = {k for k in occupied_keys(made) if k[0] in by_id[owner.id].helix_ids}
    assert {base_key(ref) for ref in by_id[owner.id].base_ids} == expected
    for h in made.helices:
        if h.id in before:
            np.testing.assert_array_equal(deformed_nucleotide_arrays(h, made)['positions'], before[h.id])
    assert layers.model_dump_json() == original
    _verified(Design.model_validate_json(made.model_dump_json()))
    state.undo()
    assert state.get_or_404().cluster_transforms == layers.cluster_transforms
    state.redo()
    assert state.get_or_404().cluster_transforms == made.cluster_transforms
    crud.revert_to_before_feature(len(made.feature_log) - 1)
    assert state.get_or_404().cluster_transforms == layers.cluster_transforms


def test_partial_base_layer_still_refuses(layers):
    from backend.api.routes_clusters import PatchClusterBody, update_cluster
    owner = next(c for c in layers.cluster_transforms if c.name == 'Layer 1')
    update_cluster(owner.id, PatchClusterBody(base_ids=owner.base_ids[:-1]))
    with pytest.raises(ValueError, match='partial duplex selection'):
        preflight(state.get_or_404(), dict(cluster_id=owner.id, position_bp=48, angle_deg=90, direction_deg=0))


def test_legacy_corner_does_not_silently_accept_new_membership(layers):
    owner = next(c for c in layers.cluster_transforms if c.name == 'Layer 1')
    command = CornerCommand(cluster_id=owner.id, position_bp=48, angle_deg=90,
                            direction_deg=0, operation_id='legacy', _proof_version=3)
    with pytest.raises(ValueError, match='whole-duplex placement membership'):
        build(layers, command.model_dump(mode='json', by_alias=True))


def test_corner_can_then_target_the_other_layer(layers):
    parent_id = next(c.id for c in layers.cluster_transforms if c.is_default)
    layer_ids = [c.id for c in layers.cluster_transforms if not c.is_default]
    for owner_id in layer_ids:
        source, revision = state.copy_for_persist()
        create_corner(CreateCornerRequest(cluster_id=owner_id, position_bp=48,
            angle_deg=90, direction_deg=0, expected_design_id=source.id, expected_revision=revision))
    result = Design.model_validate_json(state.get_or_404().model_dump_json())
    groups = {c.id: c for c in result.cluster_transforms}
    assert len(groups[parent_id].helix_ids) == 12
    assert all(len(groups[cid].helix_ids) == 6 for cid in layer_ids)
    _verified(result)
