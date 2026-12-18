"""Transport tests use numerical columns only, independent of authoring state."""
import numpy as np
import pytest

from backend.api.doc_context import set_current_doc, reset_current_doc
from backend.api.geometry_transfer import requested, encode
from backend.core.display_array_cache import ArrayCache
from backend.core.native_geometry_binary import pack_geometry_binary, unpack_geometry_binary


def packet(token, payload):
    handle = requested.set(token)
    try:
        return unpack_geometry_binary(pack_geometry_binary(encode(payload)))
    finally:
        requested.reset(handle)


def columns():
    bp = np.arange(10)
    return {'bp': bp, 'sid': ['A'] * len(bp),
            **{field: np.zeros((10, 4 if field == 'sq' else 3))
               for field in ['bb', 'bs', 'bn', 'at', 'sp', 'sq']}}


def test_ordered_copies_and_exact_sign_preserve_metadata_and_source():
    bucket = columns()
    bucket['bp'][3] = 2
    bucket['bb'][3, 1] = 4.
    original = {'nucleotides_compact': {'a': {'FORWARD': bucket}}}
    assert encode(original) is original
    initial = packet('v1', original)
    token = initial['geometry_rows']['token']
    bucket['bp'][4] = 2
    bucket['bb'][2, 0] = -0.
    bucket['sid'][0] = 'B'
    updated = packet(token, original)
    assert updated['geometry_rows']['reused'] == 8
    out = updated['nucleotides_compact']['a']['FORWARD']
    assert out['sid'][0] == 'B'
    assert out['pose_rows']['copy'] == [0, 1, -1, 3, -1, 5, 6, 7, 8, 9]
    assert np.signbit(out['pose_rows']['values'][0])
    assert 'pose_rows' not in bucket
    assert packet(token, original)['geometry_rows']['reused'] == 8
    assert packet(updated['geometry_rows']['token'], original)['geometry_rows']['reused'] == 10


def test_isolated_assembly_and_pose_dictionaries_and_eviction(monkeypatch):
    import backend.api.geometry_transfer as transfer
    source = {'nucleotides_compact': {'a': {'R': columns()}},
              'straight_positions_by_helix': {'a': {'R': columns()}}}
    data = {'sources': {'first': source, 'second': source}}
    first = packet('v1', data)['geometry_rows']['token']
    assert packet(first, data)['geometry_rows']['reused'] == 40
    handle = set_current_doc('different-doc')
    try:
        assert packet(first, data)['geometry_rows']['base'] is None
    finally:
        reset_current_doc(handle)
    assert 'geometry_rows' not in packet(first, dict(source, partial_geometry=True))
    monkeypatch.setattr(transfer, '_LIMIT', 1)
    assert 'geometry_rows' not in packet(first, data)


def test_readonly_cache_evicts_by_bytes():
    cache = ArrayCache(1100)
    make = lambda: {'a': np.zeros(5)}
    value = cache.get(1, make)
    assert cache.get(1, make) is value
    with pytest.raises(ValueError):
        value['a'][0] = 1
    cache.get(2, make)
    assert cache.get(1, make) is not value


def test_local_mark_add_remove_and_paired_history_match_fresh_geometry():
    from backend.api import headless_build as hb, state
    from backend.api.crud import BundleRequest, create_bundle
    from backend.api.mark_geometry import mark_geometry
    from backend.api.part_geometry_response import miter_payload
    from backend.api.routes_loop_skip import LoopSkipInsertRequest, insert_loop_skip
    from backend.core.native_compact_geometry import geometry_arrays_to_lists
    with hb.scratch_session():
        create_bundle(BundleRequest(cells=[[0, 0], [0, 1]], length_bp=32, ligate_adjacent=False))
        source = state.get_or_404()
        hb.transform_cluster(source.cluster_transforms[0].id, translation=[10, 3, 2], log=True)
        hid = source.helices[0].id
        handle = requested.set('v1')
        try:
            for delta in (2, -1, 0):
                before = state.get_or_404().model_copy(deep=True)
                result = insert_loop_skip(LoopSkipInsertRequest(helix_id=hid, bp_index=8, delta=delta))
                body = unpack_geometry_binary(result.body)
                assert body['changed_helix_ids'] == [hid]
                assert body['partial_geometry'] and body['straight_geometry_partial']
                after = state.get_or_404()
                for current, patch in ((after, body), (before, mark_geometry(after, before))):
                    full = geometry_arrays_to_lists(miter_payload(current, True, reuse_arrays=False))
                    for key in ('straight_positions_by_helix', 'nucleotides_compact'):
                        assert patch[key] == {hid: full[key][hid]}
                    for key in ('helix_axes', 'straight_helix_axes'):
                        assert patch[key] == [a for a in full[key] if a['helix_id'] == hid]
        finally:
            requested.reset(handle)


def test_json_positions_uses_same_dictionary_and_never_mutates_cached_records():
    import orjson
    from backend.api.json_response import ORJSONResponse
    from backend.core.native_compact_geometry import geometry_arrays_to_lists
    payload = geometry_arrays_to_lists({'positions_by_helix': {'a': {'FORWARD': columns()}}})
    handle = requested.set('v1')
    try:
        first = orjson.loads(ORJSONResponse(payload).body)
        requested.set(first['geometry_rows']['token'])
        second = orjson.loads(ORJSONResponse(payload).body)
        assert second['geometry_rows']['reused'] == 10
        assert second['positions_by_helix']['a']['FORWARD']['pose_rows']['copy'] == 'all'
    finally:
        requested.reset(handle)
    assert orjson.loads(ORJSONResponse(payload).body) == payload
