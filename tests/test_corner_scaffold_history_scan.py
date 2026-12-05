"""Corner recognition must inspect full histories, including grouped commands."""
from types import SimpleNamespace as Row
from backend.core.corner_scaffold_policy import native_corner_links
from backend.core.corner_scaffold_policy import corner_routing_links, corner_routing_version


def entry(identity, kind='metadata-update', params=None, suppressed=False):
    return Row(id=identity, feature_type='snapshot', op_kind=kind,
               params=params or {}, suppressed=suppressed)


def test_long_grouped_history_finds_late_corner_without_accepting_join_or_suppressed_rows():
    groups = [Row(id=f'g{i}', feature_type='routing-cluster', suppressed=False,
                  children=[entry(f'f{i}')]) for i in range(1104)]
    groups += [entry('corner', 'corner', {'operation_id': 'native', '_proof_version': 1}),
               entry('join', 'cluster-join', {'operation_id': 'join', '_proof_version': 1}),
               entry('hidden', 'corner', {'operation_id': 'hidden', '_proof_version': 1}, True)]
    links = [Row(id=f'{name}:seam:'+'a'*24) for name in ['native','join','hidden']]
    assert native_corner_links(Row(feature_log=groups, forced_ligations=links)) == (links[0],)


def test_empty_history_has_no_native_corner_links():
    assert native_corner_links(Row(feature_log=[], forced_ligations=[])) == ()


def test_corner_style_joins_are_recognized_by_their_recorded_bridge_seed():
    kinds = ('corner', 'corner_t', 'end_to_side')
    rows = [entry(method, 'cluster-join', dict(method=method, fixed_cluster_id='side',
            bridge_identity_seed=method, _proof_version=1)) for method in kinds]
    links = [Row(id=f'{method}:seam:'+'a'*24) for method in kinds]
    assert native_corner_links(Row(feature_log=rows, forced_ligations=links)) == tuple(links)
    for params in [dict(rows[-1].params, mode='free'), dict(rows[-1].params, method='standard'),
                   dict(rows[-1].params, _proof_version=True), dict(rows[-1].params, _proof_version=99)]:
        assert native_corner_links(Row(feature_log=[entry('bad','cluster-join',params)], forced_ligations=links)) == ()


def test_saved_empty_corner_selection_remains_empty_after_join_recognition():
    link = Row(id='join:seam:' + 'a' * 24)
    design = Row(feature_log=[entry('join', 'cluster-join', dict(method='end_to_side',
        fixed_cluster_id='side', bridge_identity_seed='join', _proof_version=1))], forced_ligations=[link])
    assert native_corner_links(design) == (link,)
    with corner_routing_version(6, []):
        assert corner_routing_links(design) == ()
