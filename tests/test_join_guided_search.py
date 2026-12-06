"""Corner-local retries must save work without discarding broader fallbacks."""
from copy import deepcopy

import pytest

from backend.core.cluster_join_t import TCornerJoinRequest
from backend.core.join_candidate_search import CornerCandidateSearch


@pytest.fixture
def case():
    body = TCornerJoinRequest(method='corner_t', algorithm_version=5,
                              fixed_cluster_id='host', moving_cluster_id='stem',
                              expected_design_id='test', expected_revision=0)
    report = dict(cuts=[dict(host_helix_id='h', shaft_helix_id='s', side=-1,
                            canonical_offsets=dict(candidate_index=1, candidate_count=2))],
                  bridges=[dict(id='corner', role='corner', insert_count_key='failed', extra_bases=3,
                                **{'from': {'helix_id': 'h'}, 'to': {'helix_id': 's'}}),
                           dict(id='reciprocal', role='corner', insert_count_key='good', extra_bases=3),
                           dict(id='short', role='short', insert_count_key='short', extra_bases=2)])
    checks = dict(join_clashes=0, ring_piercings=1, max_seam_bond_nm=.16,
                  conflict_link_ids=['corner'], conflict_helix_ids=[])
    return body, report, checks


def test_corner_lengths_precede_unrelated_short_offsets(case):
    body, report, checks = case
    search = CornerCandidateSearch(body)
    requests = iter(search)
    next(requests)
    search.observe(report, checks)
    for count in (4, 5, 6):
        trial = next(requests)
        assert trial.short_connection_offset_bp == 0
        assert trial.seam_insert_counts == {'failed': count}
        report = deepcopy(report)
        report['bridges'][0]['extra_bases'] = count
        search.observe(report, {**checks, 'ring_piercings': int(count != 6)})
    assert list(requests) == []
    assert search.report()['stop_reason'] == 'validated'
    assert not body.seam_insert_counts


@pytest.mark.parametrize('failure', ['bound', 'construction', 'short', 'unattributed'])
def test_failed_corner_branch_restores_canonical_state_and_resumes(case, failure):
    body, report, checks = case
    body = body.model_copy(update=dict(max_bridge_nt=4, corner_candidate_indices={'h|s|-1': 1}))
    search = CornerCandidateSearch(body)
    requests = iter(search)
    next(requests)
    search.observe(report, checks)
    trial = next(requests)
    assert trial.seam_insert_counts == {'failed': 4}
    if failure == 'construction':
        search.reject(ValueError('native construction rejected'))
    else:
        report = deepcopy(report)
        report['bridges'][0]['extra_bases'] = 4
        if failure == 'short':
            checks = {**checks, 'conflict_link_ids': ['short']}
        if failure == 'unattributed':
            checks = {**checks, 'conflict_helix_ids': ['neighbor']}
        search.observe(report, checks)
    resumed = next(requests)
    assert resumed.short_connection_offset_bp == -1
    assert resumed.corner_candidate_indices == body.corner_candidate_indices
    assert resumed.seam_insert_counts == body.seam_insert_counts
    assert search.phase == 'canonical'
    search.observe(report, {**checks, 'ring_piercings': 0})
    assert list(requests) == []


@pytest.mark.parametrize('links,helices', [(['corner', 'short'], []),
                                         (['corner', 'unknown'], []),
                                         (['corner'], ['neighbor']), ([], [])])
def test_mixed_or_unattributed_faults_keep_station_search(case, links, helices):
    body, report, checks = case
    search = CornerCandidateSearch(body)
    requests = iter(search)
    next(requests)
    search.observe(report, {**checks, 'conflict_link_ids': links, 'conflict_helix_ids': helices})
    trial = next(requests)
    assert trial.short_connection_offset_bp == -1
    assert not trial.seam_insert_counts


def test_available_canonical_cut_is_tried_before_corner_count_probe(case):
    body, report, checks = case
    report['cuts'][0]['canonical_offsets']['candidate_count'] = 3
    search = CornerCandidateSearch(body)
    requests = iter(search)
    next(requests)
    search.observe(report, checks)
    trial = next(requests)
    assert trial.corner_candidate_indices == {'h|s|-1': 2}
    assert not trial.seam_insert_counts


def test_corner_probe_obeys_total_attempt_bound(case):
    body, report, checks = case
    search = CornerCandidateSearch(body, limit=2)
    requests = iter(search)
    next(requests)
    search.observe(report, checks)
    next(requests)
    report['bridges'][0]['extra_bases'] = 4
    search.observe(report, checks)
    assert list(requests) == []
    assert len(search.report()['attempts']) == 2
    assert search.report()['stop_reason'] == 'bounded-search-limit'
