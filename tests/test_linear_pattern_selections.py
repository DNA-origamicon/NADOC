"""First-stage selections, rigid placement, existing-site occupancy and replay."""
import numpy as np
import pytest

from backend.api.pattern_features import build_pattern
from backend.core.models import Design, Domain, Strand, Nanoparticle, ProteinAsset, ProteinAttachment, ProteinTargetFree, ProteinAtom
from tests.test_circular_pattern import source_design

SEED = '34811fa7-d430-4cb8-a4d4-23fe3b659f50'


def pattern(d, **kwargs):
    return build_pattern('linear-pattern', d, dict(instances=3, spacing=10, direction='X', **kwargs), id_seed=SEED)[0]


def test_selected_strand_copies_only_its_dna_and_replays_exactly():
    d = source_design()
    s = d.strands[0]
    before = d.model_dump_json()
    out = pattern(d, strand_ids=[s.id])
    assert d.model_dump_json() == before
    assert len(out.strands) == len(d.strands) + 2
    assert len(out.helices) == len(d.helices) + 2
    assert out.model_dump_json() == pattern(d, strand_ids=[s.id]).model_dump_json()
    Design.model_validate_json(out.model_dump_json())
    from backend.core.design_geometry import fitting_geometry
    original = [n['backbone_position'] for n in fitting_geometry(d) if n['strand_id'] == s.id]
    for i, copied in enumerate(out.strands[len(d.strands):], 1):
        positions = [n['backbone_position'] for n in fitting_geometry(out) if n['strand_id'] == copied.id]
        assert np.allclose(positions, np.asarray(original) + [10*i, 0, 0])


def test_domain_copies_only_requested_run_and_sequence():
    d = source_design()
    a, b = d.strands[:2]
    a.domains.extend(b.domains)
    a.sequence = 'A' * (abs(a.domains[0].end_bp-a.domains[0].start_bp)+1) + 'T' * (abs(b.domains[0].end_bp-b.domains[0].start_bp)+1)
    out = pattern(d, domains=[dict(strand_id=a.id, domain_index=1)])
    assert len(out.strands[-1].domains) == 1
    assert set(out.strands[-1].sequence) == {'T'}


def test_rigid_element_pattern_and_deterministic_ids():
    atom = ProteinAtom(serial=1, name='CA', element='C', res_name='ALA', chain_id='A', res_seq=1, x=0, y=0, z=0)
    d = Design(nanoparticles=[Nanoparticle(id='np', diameter_nm=5)],
        protein_assets=[ProteinAsset(id='asset', atoms=[atom])],
        protein_attachments=[ProteinAttachment(id='protein', asset_id='asset', target=ProteinTargetFree())])
    out = pattern(d, protein_ids=['protein'], nanoparticle_ids=['np'])
    assert len(out.nanoparticles) == len(out.protein_attachments) == 3
    assert out.nanoparticles[-1].pose.to_array()[0, 3] == 20
    assert out.protein_attachments[-1].pose.to_array()[0, 3] == 20
    assert out.model_dump_json() == pattern(d, protein_ids=['protein'], nanoparticle_ids=['np']).model_dump_json()


def test_existing_sites_copy_without_new_helices_and_reject_occupied_or_offsite():
    d = source_design()
    h = d.helices[0]
    # Translation-equivalent empty helix sites are valid destinations.
    d.cluster_transforms = []
    d.strands = [s for s in d.strands if all(x.helix_id == h.id for x in s.domains)][:1]
    for i in [1, 2]:
        copy = h.model_copy(deep=True, update={'id': f'target{i}', 'grid_pos': None})
        # Both source and target use the same free-helix phase.
        copy.axis_start.x += 10*i; copy.axis_end.x += 10*i
        d.helices.append(copy)
    h.grid_pos = None
    out = pattern(d, strand_ids=[d.strands[0].id], dna_placement='existing')
    assert len(out.helices) == len(d.helices)
    assert [s.domains[0].helix_id for s in out.strands[1:]] == ['target1', 'target2']
    with pytest.raises(ValueError, match='occupied'):
        pattern(out, strand_ids=[d.strands[0].id], dna_placement='existing')
    with pytest.raises(ValueError, match='phase-matched'):
        build_pattern('linear-pattern', d, dict(instances=2, spacing=9, strand_ids=[d.strands[0].id], dna_placement='existing'))


def test_invalid_selection_is_transactional():
    d = source_design()
    original = d.model_dump_json()
    with pytest.raises(ValueError, match='no longer exists'):
        pattern(d, strand_ids=['missing'])
    assert d.model_dump_json() == original


def overhang_source(*, five=False, lattice="HONEYCOMB", source_index=0):
    from backend.core.lattice import make_bundle_segment, make_overhang_extrude
    from backend.core.crossover_positions import crossover_neighbor
    from backend.core.models import StrandType, Direction
    d = make_bundle_segment(Design(lattice_type=lattice), [(0, 0)], 110, 'XY', 0, 'both')
    period = 32 if lattice == 'SQUARE' else 21
    staple = next(s for s in d.strands if s.strand_type == StrandType.STAPLE)
    direction = staple.domains[0].direction
    bp = next(i for i in range(4, 20) if crossover_neighbor(d.lattice_type, 0, 0, i, is_scaffold=False))
    cell = crossover_neighbor(d.lattice_type, 0, 0, bp, is_scaffold=False)
    step = 1 if direction == Direction.FORWARD else -1
    strands = [s for s in d.strands if s.strand_type != StrandType.STAPLE]
    for i in range(3):
        end = bp + i*period
        start, finish = (end, end+3*step) if five else (end-3*step, end)
        strands.append(Strand(id=f'staple{i}', domains=[Domain(helix_id=d.helices[0].id, start_bp=start, end_bp=finish, direction=direction)]))
    d = d.copy_with(strands=strands)
    d = make_overhang_extrude(d, d.helices[0].id, bp + source_index*period, direction, five, *cell, 4)
    return d


@pytest.mark.parametrize('five', [False, True])
def test_overhang_pattern_uses_valid_sites_skips_missing_and_retains_native_identity(five):
    from backend.core.constants import BDNA_RISE_PER_BP
    d = overhang_source(five=five)
    original = d.model_dump_json()
    params = dict(instances=4, spacing=21*BDNA_RISE_PER_BP, direction='Z', overhang_ids=[d.overhangs[0].id])
    out, _, reports = build_pattern('linear-pattern', d, params, id_seed=SEED)
    assert d.model_dump_json() == original
    assert len(out.overhangs) == 3
    assert not out.extensions
    assert len(reports[0].skipped) == 1
    assert out.model_dump_json() == build_pattern('linear-pattern', d, params, id_seed=SEED)[0].model_dump_json()
    assert all(len(out.find_strand(o.strand_id).domains) == 2 for o in out.overhangs)
    with pytest.raises(ValueError, match='No valid overhang'):
        build_pattern('linear-pattern', d, {**params, 'spacing': 1}, id_seed=SEED)


def test_recorded_selection_saved_reopened_and_independently_replayed():
    from backend.api import crud
    from backend.core.models import SnapshotLogEntry
    from backend.core.part_history_contract import create_empty_part
    from tests.test_group_organization_history import _append, _verified, _poison
    d = create_empty_part('Linear selection replay', 'HONEYCOMB')
    inputs = crud.BundleRequest(cells=[[0, 0]], length_bp=14, name=d.metadata.name, history_seed=SEED).model_dump(mode='json')
    d = _append(d, SnapshotLogEntry(id='bundle', op_kind='bundle-create', label='Bundle', params={**inputs, '_proof_version': 1}))
    params = dict(instances=3, spacing=10, direction='X', strand_ids=[d.strands[0].id], history_seed=SEED, _proof_version=1)
    d = _append(d, SnapshotLogEntry(id='pattern', op_kind='linear-pattern', label='Linear pattern', params=params))
    reopened = Design.model_validate_json(d.model_dump_json())
    assert reopened.feature_log[-1].params['strand_ids'] == params['strand_ids']
    _verified(_poison(reopened))


@pytest.mark.parametrize("next_period", [False, True])
def test_overhang_history_edit_restores_modified_attachment_strands(next_period):
    from backend.api import state
    from backend.api.pattern_features import edit_pattern_feature
    from backend.core.models import SnapshotLogEntry
    from backend.core.constants import BDNA_RISE_PER_BP
    before = overhang_source()
    params = dict(instances=3, spacing=21*BDNA_RISE_PER_BP, direction='Z', overhang_ids=[before.overhangs[0].id],
                  next_helical_period=next_period)
    after = build_pattern('linear-pattern', before, params, id_seed=SEED)[0]
    pre, pre_size = state.encode_design_snapshot(before)
    post, post_size = state.encode_design_snapshot(after)
    entry = SnapshotLogEntry(id=SEED, op_kind='linear-pattern', label='Linear pattern', params=params,
        design_snapshot_gz_b64=pre, snapshot_size_bytes=pre_size,
        post_state_gz_b64=post, post_state_size_bytes=post_size)
    after.feature_log = [entry]
    edited = edit_pattern_feature(after, 0, {'instances': 2})
    assert len(edited.overhangs) == 2
    assert edited.find_strand('staple2') == before.find_strand('staple2')


def test_identity_frame_overhangs_preserve_parent_ownership_and_sequence():
    from backend.core.models import ClusterRigidTransform
    from backend.core.lattice_frame_model import LatticeFrame
    from backend.core.constants import BDNA_RISE_PER_BP
    from backend.api.pattern_features import pattern_mutation_report
    d = overhang_source()
    d.cluster_transforms = [ClusterRigidTransform(id='root', helix_ids=[h.id for h in d.helices])]
    d.lattice_frames = [LatticeFrame(id='frame', placement_cluster_id='root')]
    for h in d.helices:
        h.lattice_frame_id = 'frame'
    d.overhangs[0].sequence = 'ATGC'
    for s in d.strands:
        s.sequence = 'N' * sum(abs(x.end_bp-x.start_bp)+1 for x in s.domains)
    out, ids, reports = build_pattern('linear-pattern', d,
        dict(instances=3, spacing=21*BDNA_RISE_PER_BP, direction='Z', overhang_ids=[d.overhangs[0].id]), id_seed=SEED)
    assert all(out.find_helix(hid).lattice_frame_id == 'frame' for hid in ids)
    assert set(pattern_mutation_report(ids, reports).new_helix_origins.values()) <= {d.helices[0].id}
    assert all(o.helix_id in out.cluster_transforms[0].helix_ids or o.helix_id in ids for o in out.overhangs)
    assert out.find_strand('staple1').sequence.endswith('ATGC')
    Design.model_validate_json(out.model_dump_json())


def test_http_preview_is_readonly_and_committed_pattern_replays():
    from fastapi.testclient import TestClient
    from backend.api import crud, state
    from backend.api.main import app
    from backend.api.doc_context import get_current_doc
    from backend.api.headless_build import scratch_session
    from backend.api.part_history_verification import verify_current_part
    from backend.core.models import LatticeType
    with scratch_session(LatticeType.HONEYCOMB):
        crud.create_bundle(crud.BundleRequest(cells=[[0, 0]], length_bp=14))
        source = state.get_or_404()
        client = TestClient(app, headers={'X-NADOC-Doc': get_current_doc()})
        body = dict(instances=2, spacing=10, strand_ids=[source.strands[0].id],
                    expected_design_id=source.id, expected_revision=state.revision())
        before = source.model_dump_json()
        response = client.post('/api/design/linear-pattern/preview', json=body)
        assert response.status_code == 200, response.text
        assert response.json()['new_strands'] == 1
        assert state.get_or_404().model_dump_json() == before
        response = client.post('/api/design/linear-pattern/preview', json={**body, 'expected_revision': body['expected_revision']+1})
        assert response.status_code == 409
        response = client.post('/api/design/linear-pattern', json=body)
        assert response.status_code == 200, response.text
        assert verify_current_part()['status'] == 'verified'
        created = state.get_or_404()
        response = client.post(f'/api/design/features/{len(created.feature_log)-1}/edit', json={
            'params': {'instances': 3}, 'expected_design_id': created.id,
            'expected_revision': state.revision(), 'expected_feature_id': created.feature_log[-1].id})
        assert response.status_code == 200, response.text
        assert len(state.get_or_404().strands) == len(source.strands) + 2
        evidence = verify_current_part()
        assert evidence['status'] == 'verified', evidence


def test_independent_dna_refuses_unhandled_overhang_chain_ownership():
    d = overhang_source()
    # This unsupported incoming reference must be refused before copying, not
    # silently cleared by the legacy clipboard engine.
    d.overhangs[0].parent_overhang_id = 'parent-segment'
    with pytest.raises(ValueError, match='chained overhang ownership'):
        pattern(d, strand_ids=[d.overhangs[0].strand_id])


@pytest.mark.parametrize('kind', ['strand', 'domain', 'cluster', 'nanoparticle', 'protein', 'overhang'])
def test_preview_returns_visible_geometry_for_each_source_kind(monkeypatch, kind):
    from backend.api import routes_clusters
    from backend.core.constants import BDNA_RISE_PER_BP
    d = source_design()
    params = dict(instances=2, spacing=10, direction='X')
    if kind == 'overhang':
        d = overhang_source()
        params.update(overhang_ids=[d.overhangs[0].id], spacing=21*BDNA_RISE_PER_BP, direction='Z')
    elif kind == 'nanoparticle':
        d.nanoparticles = [Nanoparticle(id='np', diameter_nm=5)]
        params['nanoparticle_ids'] = ['np']
    elif kind == 'protein':
        atom = ProteinAtom(serial=1, name='CA', element='C', res_name='ALA', chain_id='A', res_seq=1, x=0, y=0, z=0)
        d.protein_assets = [ProteinAsset(id='asset', atoms=[atom])]
        d.protein_attachments = [ProteinAttachment(id='protein', asset_id='asset', target=ProteinTargetFree())]
        params['protein_ids'] = ['protein']
    elif kind == 'domain':
        params['domains'] = [dict(strand_id=d.strands[0].id, domain_index=0)]
    elif kind == 'cluster':
        params['cluster_ids'] = [d.cluster_transforms[0].id]
    else:
        params['strand_ids'] = [d.strands[0].id]
    before = d.model_dump_json()
    monkeypatch.setattr(routes_clusters.design_state, 'get_or_404', lambda: d)
    result = routes_clusters.preview_linear_pattern(routes_clusters.LinearPatternBody(**params))
    if kind in ('nanoparticle', 'protein'):
        assert result['ellipsoids'] and not result['cylinders']
        solid = result['ellipsoids'][0]
        assert np.isfinite(solid['transform']).all()
        assert all(r > 0 for r in solid['radii'])
        assert solid['radii'] == ([2.5]*3 if kind == 'nanoparticle' else [.18]*3)
    else:
        assert result['cylinders'] and not result['ellipsoids']
        assert all(np.isfinite([c['start'], c['end']]).all() and c['radius'] == 1 for c in result['cylinders'])
        if kind in ('strand', 'domain'):
            assert len(result['cylinders']) == 1
            cylinder = result['cylinders'][0]
            domain = d.strands[0].domains[0]
            expected_length = (abs(domain.end_bp-domain.start_bp)+1) * BDNA_RISE_PER_BP
            assert np.linalg.norm(np.subtract(cylinder['end'], cylinder['start'])) == pytest.approx(expected_length)
    assert d.model_dump_json() == before


@pytest.mark.parametrize('five', [False, True])
def test_next_period_skips_missing_sites_and_searches_backwards(five):
    d = overhang_source(five=five)
    # Remove the first destination; the second period must become copy 1.
    d.strands = [s for s in d.strands if s.id != 'staple1']
    params = dict(instances=3, spacing=0, direction='Z',
                  overhang_ids=[d.overhangs[0].id], next_helical_period=True)
    out, _, reports = build_pattern('linear-pattern', d, params, id_seed=SEED)
    assert len(out.overhangs) == 2
    assert out.overhangs[-1].strand_id == 'staple2'
    assert len(reports[0].skipped) == 1
    assert out == build_pattern('linear-pattern', d, params, id_seed=SEED)[0]
    with pytest.raises(ValueError, match='helix axis'):
        build_pattern('linear-pattern', d, {**params, 'direction': 'X'}, id_seed=SEED)
    with pytest.raises(ValueError, match='one-dimensional'):
        build_pattern('linear-pattern', d, {**params, 'two_dimensional': True}, id_seed=SEED)
    # The remaining preceding attachment is occupied, never create free tails.
    reverse = {**params, 'direction': 'Custom', 'vector': [0, 0, -1],
               'overhang_ids': [out.overhangs[-1].id]}
    with pytest.raises(ValueError, match='No valid overhang'):
        build_pattern('linear-pattern', out, reverse, id_seed=SEED)
    complete = overhang_source(five=five)
    forward = build_pattern('linear-pattern', complete, {**params, 'instances': 2}, id_seed=SEED)[0]
    reverse['overhang_ids'] = [forward.overhangs[-1].id]
    # Original and lower sites are occupied; backwards must not duplicate them.
    with pytest.raises(ValueError, match='No valid overhang'):
        build_pattern('linear-pattern', forward, reverse, id_seed=SEED)


@pytest.mark.parametrize('lattice,period', [('HONEYCOMB', 21), ('SQUARE', 32)])
@pytest.mark.parametrize('five', [False, True])
def test_next_period_lattice_and_reverse(lattice, period, five):
    d = overhang_source(five=five, lattice=lattice, source_index=2)
    params = dict(instances=3, spacing=10, direction='Custom', vector=[0, 0, -1],
                  overhang_ids=[d.overhangs[0].id], next_helical_period=True)
    out, _, reports = build_pattern('linear-pattern', d, params, id_seed=SEED)
    assert len(out.overhangs) == 3
    assert not reports[0].skipped
    assert [o.strand_id for o in out.overhangs[1:]] == ['staple1', 'staple0']
    roots = []
    for o in out.overhangs:
        strand = out.find_strand(o.strand_id)
        anchor = strand.domains[1 if five else -2]
        roots.append(anchor.start_bp if five else anchor.end_bp)
    assert roots == [roots[0], roots[0]-period, roots[0]-2*period]
    assert not out.extensions


def native_period_source(*, length_bp=110, periods=3):
    """Two sources built solely through recorded editor commands, for app/replay tests."""
    from backend.api import headless_build as build
    from backend.core.models import LatticeType, StrandType
    from backend.core.crossover_positions import crossover_neighbor
    with build.scratch_session(LatticeType.SQUARE):
        d = build.create_bundle([(0, 0), (0, 2)], length_bp, lattice=LatticeType.SQUARE,
                                name='__e2e__linear-period')
        for h in list(d.helices):
            staple = next(s for s in d.strands if s.strand_type == StrandType.STAPLE
                          and s.domains[0].helix_id == h.id)
            direction = staple.domains[0].direction
            bp = next(i for i in range(4, 20) if crossover_neighbor(d.lattice_type, *h.grid_pos, i, is_scaffold=False))
            cell = crossover_neighbor(d.lattice_type, *h.grid_pos, bp, is_scaffold=False)
            for end in [bp + 32*i for i in range(periods)]:
                d = build.nick(h.id, end, direction)
            d = build.overhang_extrude(h.id, bp, direction=direction, is_five_prime=False,
                                      neighbor_row=cell[0], neighbor_col=cell[1], length_bp=4)
        return d.model_copy(deep=True)


def test_helical_period_native_feature_saved_reopened_replayed():
    from backend.core.models import SnapshotLogEntry
    from tests.test_group_organization_history import _append, _poison
    from backend.core.part_history_contract import assess_part_history
    from backend.api.part_proof_commands import execute, dependencies
    d = native_period_source()
    params = dict(instances=3, spacing=10, direction='Z', next_helical_period=True,
                  overhang_ids=[o.id for o in d.overhangs], history_seed=SEED, _proof_version=1)
    d = _append(d, SnapshotLogEntry(id='period-pattern', op_kind='linear-pattern', label='Linear pattern', params=params))
    reopened = Design.model_validate_json(d.model_dump_json())
    assert len(reopened.overhangs) == 6
    assert reopened.feature_log[-1].params['next_helical_period'] is True
    report = assess_part_history(_poison(reopened), execute=execute, dependencies=dependencies)
    assert report["status"] == "verified", report
    assert report["native_editable"] is True
    assert report["checked_commands"] == 10  # bundle, six nicks, two extrusions, pattern


def test_next_period_skips_an_already_occupied_attachment():
    d = overhang_source()
    params = dict(instances=2, spacing=10, direction='Z', next_helical_period=True,
                  overhang_ids=[d.overhangs[0].id])
    occupied = build_pattern('linear-pattern', d, params, id_seed=SEED)[0]
    result = build_pattern('linear-pattern', occupied, params, id_seed='second-pattern')[0]
    assert len(result.overhangs) == 3
    assert result.overhangs[-1].strand_id == 'staple2'
    assert result.overhangs[1] == occupied.overhangs[1]


@pytest.mark.parametrize('five', [False, True])
def test_period_checks_full_span_without_source_geometry(five, monkeypatch):
    from backend.core.constants import BDNA_RISE_PER_BP as rise
    from backend.core.models import Direction
    from backend.core import design_geometry
    d = overhang_source(five=five)
    source = d.overhangs[0]
    target = d.find_strand('staple1').domains[0]
    parent = d.find_helix(target.helix_id)
    bp = target.start_bp if five else target.end_bp
    root_z = parent.axis_start.z + (bp-parent.bp_start)*rise
    sign = (1 if target.direction == Direction.FORWARD else -1) * (1 if five else -1)
    # The attachment is vacant; only the second interior bp is occupied.
    obstacle = d.find_helix(source.helix_id).model_copy(deep=True)
    obstacle.id = 'span-obstacle'
    obstacle.bp_start = 0
    obstacle.length_bp = 1
    obstacle.axis_start.z = root_z + sign*2*rise
    obstacle.axis_end.z = obstacle.axis_start.z + rise
    d.helices.append(obstacle)
    def no_geometry(*args, **kwargs):
        raise AssertionError('Period site search must not materialize molecular geometry')
    monkeypatch.setattr(design_geometry, 'fitting_geometry', no_geometry)
    out, _, reports = build_pattern('linear-pattern', d, dict(instances=2, spacing=0,
        direction='Z', next_helical_period=True, overhang_ids=[source.id]), id_seed=SEED)
    assert out.overhangs[-1].strand_id == 'staple2'
    assert len(out.overhangs) == 2
