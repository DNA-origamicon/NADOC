"""Atomic multi-delete uses native construction and independently replayable survivors."""
import pytest
from fastapi import HTTPException
from backend.api import headless_build, state
from backend.api.crud import BundleRequest, create_bundle
from backend.api.feature_multi_delete import DeleteFeaturesRequest, delete_features
from backend.api.part_history_verification import verify_current_part


def test_selected_producer_and_consumer_delete_atomically_and_undo():
    with headless_build.scratch_session():
        create_bundle(BundleRequest(cells=[[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]], length_bp=32))
        from backend.api.routes_cluster_joints import _build_add_joint
        source = state.get_or_404()
        params = dict(joint_id='joint', cluster_id=source.cluster_transforms[0].id,
                      local_axis_origin=[0, 0, 0], local_axis_direction=[0, 0, 1])
        state.mutate_with_minor_log(op_subtype='joint-place', label='Joint', params=params,
                                   fn=lambda d: _build_add_joint(d, params))
        before, revision = state.get_design_with_revision()
        preview = delete_features(DeleteFeaturesRequest(targets=[{'index': 0}]))
        assert preview['needs_cascade_decision']
        assert state.get_design_with_revision() == (before, revision)
        response = delete_features(DeleteFeaturesRequest(targets=[{'index': 0}, {'index': 1}]))
        assert response['feature_deletion_timing']['server_ms'] > 0
        assert not state.get_or_404().feature_log
        assert not state.get_or_404().helices
        assert verify_current_part()['status'] == 'verified'
        state.undo()
        assert state.get_or_404().feature_log == before.feature_log
        assert verify_current_part()['status'] == 'verified'


def test_invalid_selection_does_not_partially_delete():
    with headless_build.scratch_session():
        create_bundle(BundleRequest(cells=[[0, 0]], length_bp=21))
        before, revision = state.get_design_with_revision()
        with pytest.raises(HTTPException):
            delete_features(DeleteFeaturesRequest(targets=[{'index': 0}, {'index': 10}]))
        assert state.get_design_with_revision() == (before, revision)
        with pytest.raises(HTTPException) as stale:
            delete_features(DeleteFeaturesRequest(targets=[{'index': 0}], expected_revision=revision + 1))
        assert stale.value.status_code == 409
        assert state.get_design_with_revision() == (before, revision)


def test_two_routing_children_are_removed_together():
    from backend.api.routes_cluster_joints import _build_add_joint
    with headless_build.scratch_session():
        create_bundle(BundleRequest(cells=[[0, 0]], length_bp=21))
        cluster_id = state.get_or_404().cluster_transforms[0].id
        for number in range(3):
            params = dict(joint_id=f'joint-{number}', cluster_id=cluster_id,
                          local_axis_origin=[0, 0, number], local_axis_direction=[0, 0, 1])
            state.mutate_with_minor_log(op_subtype='joint-place', label='Joint', params=params,
                                       fn=lambda d, params=params: _build_add_joint(d, params))
        before = state.get_or_404()
        assert len(before.feature_log[1].children) == 3
        response = delete_features(DeleteFeaturesRequest(targets=[{'index': 1, 'sub_index': 0}, {'index': 1, 'sub_index': 2}]))
        assert not response.get('needs_cascade_decision')
        after = state.get_or_404()
        assert [joint.id for joint in after.cluster_joints] == ['joint-1']
        assert len(after.feature_log[1].children) == 1
        assert verify_current_part()['status'] == 'verified'
        state.undo()
        assert state.get_or_404() == before


def test_assembly_selection_deletes_one_transaction_and_restores_sources():
    from tests.test_assembly_history_verification import recorded
    from backend.api import assembly_state
    from backend.api.feature_multi_delete import delete_assembly_features
    from backend.api.assembly_history_verification import verify
    with headless_build.scratch_session():
        assembly_state.close_session()
        try:
            before = recorded()
            depth = assembly_state.undo_depth()
            delete_assembly_features(DeleteFeaturesRequest(targets=[{'index': 0}, {'index': 1}]))
            assert not assembly_state.get_or_404().instances
            assert assembly_state.undo_depth() == depth + 1
            assert verify(assembly_state.get_or_404())['status'] == 'verified'
            assembly_state.undo()
            assert assembly_state.get_or_404() == before
        finally:
            assembly_state.close_session()
