"""Solved-offset source identity, fractional queries, bounds and native replay."""
import numpy as np
import pytest

from backend.core.join_corner_offsets import intersection, table
from backend.core.cluster_join_t import TCornerJoinRequest


def test_intersection_retains_fractional_station():
    geo = {('h', bp, 'FORWARD'): (None, np.array([0., 0., bp * .334])) for bp in (0, 20)}
    station = intersection(geo, 'h', (0, 20), np.array([0., 0., 3.375]), np.array([0., 0., 1.]))
    assert station == pytest.approx(3.375 / .334)
    assert station != round(station)
    with pytest.raises(ValueError, match='parallel'):
        intersection(geo, 'h', (0, 20), np.zeros(3), np.array([1., 0., 0.]))
    with pytest.raises(ValueError, match='material'):
        intersection(geo, 'h', (0, 20), np.zeros(3), np.array([0., 0., 1.]))


def test_packaged_offsets_keep_complete_sources_and_omit_fitted_coordinates():
    groups, digest = table()
    rows = [r for _, _, _, entries, _ in groups for r in entries]
    assert len(rows) == 2048
    assert len({(r['condition']['incoming'], r['condition']['outgoing'], r['condition']['polarity']) for r in rows}) == 2048
    assert len(digest) == 64
    assert all(r['offsets'][0] <= 0 <= r['offsets'][1] for r in rows)
    assert all(len(r['receipt_sha256']) == 64 and len(r['insert_counts']) == 2 for r in rows)
    assert all('xyz' not in r and 'fit' not in r for r in rows)
    assert all(not xyz.flags.writeable for *_, xyz in groups)


def test_native_command_pins_library_and_rejects_changed_receipt():
    values = dict(method='corner_t', fixed_cluster_id='a', moving_cluster_id='b',
                  expected_design_id='d', expected_revision=0)
    assert TCornerJoinRequest(**values).corner_library_sha256 is None
    current = TCornerJoinRequest(**values, algorithm_version=4)
    assert current.corner_library_sha256 == table()[1]
    with pytest.raises(ValueError, match='unavailable or changed'):
        TCornerJoinRequest(**values, algorithm_version=4, corner_library_sha256='0'*64)


@pytest.mark.slow
@pytest.mark.parametrize('depth', [1, 2])
def test_end_side_records_library_offsets_without_legacy_corner_trimming(depth):
    from tests.test_cluster_join_t import native_source
    from tests.test_join_end_side import request
    from backend.core.join_end_side import propose_end_side
    from backend.api.part_corner_join_commands import recorded_candidate, parameters
    from backend.api.part_proof_commands import execute, dependencies
    from backend.core.part_history_contract import assess_part_history
    d, fixed, moving = native_source()
    body = request(d, fixed, moving, corner_depth=depth)
    result, report = propose_end_side(d, body, identity_seed='canonical-offset-test')
    assert body.algorithm_version == 4
    for cut in report['cuts']:
        r = cut['canonical_offsets']
        assert r['table_sha256'] == body.corner_library_sha256
        hs = -cut['side']
        # This fixture's stem bp axis points toward the join.
        assert cut['host_bp'] == r['reference_stations_bp'][0] + hs*r['oriented_offsets_bp'][0]
        assert cut['shaft_bp'] == r['reference_stations_bp'][1] - r['oriented_offsets_bp'][1]
        bridges = [b for b in report['bridges'] if b['role']=='corner' and
                   {b['from']['helix_id'], b['to']['helix_id']} == {cut['host_helix_id'],cut['shaft_helix_id']}]
        assert len(bridges) == 2
        for bridge in bridges:
            host_from = bridge['from']['helix_id'] == cut['host_helix_id']
            assert bridge['extra_bases'] == r['insert_counts'][0 if host_from else 1]
    saved = recorded_candidate(d, result, parameters(body, 'canonical-offset-test'))
    assert saved.feature_log[-1].params['corner_library_sha256'] == body.corner_library_sha256
    assert assess_part_history(saved, execute=execute, dependencies=dependencies)['status'] == 'verified'
