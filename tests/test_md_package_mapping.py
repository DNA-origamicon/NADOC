"""Submodel identity agrees across membership, metrics, and legacy/live readers."""
import json
from types import SimpleNamespace
import pytest
from backend.core.md_package_mapping import package_chain_map, universe_chain_map, ResidueMappingError


@pytest.fixture
def package(tmp_path):
    (tmp_path / 'submodel.json').write_text(json.dumps({
        'source_residues': [['D0', '1'], ['D0', '2'], ['D1', '1']],
        'retained_residues': [['D0', '2'], ['D1', '1']],
    }))
    (tmp_path / 'charge_audit.json').write_text(json.dumps({'segments': [
        {'segid': 'D0', 'chain_id': 'A'}, {'segid': 'D1', 'chain_id': 'AA'}]}))
    return tmp_path


MAP = {('A', 1): ('h', 0, 'FORWARD'), ('A', 2): ('__xb__', 'insert', 0),
       ('AA', 1): ('__ext_tail', 0, 'REVERSE')}
SEGMENTS = {'D0': 'A', 'D1': 'AA'}


def universe(rows):
    return SimpleNamespace(select_atoms=lambda _: [SimpleNamespace(segid=s, resid=r) for s, r in rows])


def test_shared_receipt_retains_noncontiguous_and_synthetic_addresses(package):
    expected = {k: MAP[k] for k in [('A', 2), ('AA', 1)]}
    assert package_chain_map(package / 'a.psf', MAP, SEGMENTS) == expected
    assert universe_chain_map(universe([('D0', 2), ('D1', 1)]), MAP, package, SEGMENTS) == expected
    assert len(MAP) == 3


@pytest.mark.parametrize('rows', [[('D0', 1), ('D1', 1)], [('D0', 2)], [('D0', 2), ('bad', 1)]])
def test_live_and_legacy_mapping_reject_wrong_retained_topology(package, rows):
    with pytest.raises(ResidueMappingError):
        universe_chain_map(universe(rows), MAP, package, SEGMENTS)


def test_legacy_order_cannot_fall_back_past_invalid_receipt(package):
    from backend.core.md_trajectory import _select_p_order
    # There is deliberately no PDB: a permissive PDB fallback must not be attempted.
    with pytest.raises(ResidueMappingError):
        _select_p_order(universe([('D0', 1)]), MAP, package, package / 'missing.pdb')


def test_fast_metrics_rejects_missing_retained_residue_before_reading_frames(package, monkeypatch):
    from backend.core import md_trajectory as mt
    from backend.api import ws
    monkeypatch.setattr(ws, '_cached_namd_coarse_reference', lambda *a: ((MAP, {}, {}), False))
    psf = package / 'a.psf'
    psf.write_text("PSF\n2 !NATOM\n1 D0 2 ADE P P 0 31\n2 D0 2 ADE C1' C 0 12\n")
    with pytest.raises(ResidueMappingError):
        mt._build_fast_md_metrics_ctx(psf, [], package / 'missing.pdb', object())


def test_membership_rejects_invalid_source_without_atomistic_fallback(package, monkeypatch):
    from backend.core import atomistic_to_nadoc as mapping, atomistic
    from backend.core.submodel_membership import namd_membership
    monkeypatch.setattr(mapping, 'build_namd_coarse_reference', lambda *a, **kw: ({('A', 2): MAP[('A', 2)]}, {}))
    def forbidden(*a, **kw):
        raise AssertionError('No molecular rebuild for missing identities')
    monkeypatch.setattr(atomistic, 'build_atomistic_model', forbidden)
    with pytest.raises(ResidueMappingError):
        namd_membership(package, object())


def test_live_reference_cache_changes_with_segment_mapping(tmp_path):
    from backend.api.ws import _cached_namd_coarse_reference
    from backend.core.models import Design
    pdb = tmp_path / 'a.pdb'; pdb.write_text('reference')
    design = Design(name='cache-identity')
    calls = []
    def builder(design, path, segments):
        calls.append(dict(segments)); return dict(segments), {}
    first, hit = _cached_namd_coarse_reference(design, pdb, {'D0': 'A'}, builder, lambda _: {})
    second, hit = _cached_namd_coarse_reference(design, pdb, {'D0': 'AA'}, builder, lambda _: {})
    assert not hit
    assert first[0] == {'D0': 'A'} and second[0] == {'D0': 'AA'}
    assert len(calls) == 2
