"""Evidence admission tests on synthetic numeric arrays; no molecular authoring."""
from hashlib import sha256
import json

import numpy as np
import pytest
from pydantic import ValidationError

from backend.library.corner_lookup_sources import Catalog, catalog_for_table, load_catalog


def fixture(tmp_path):
    process = tmp_path/'process.json'
    process.write_text('{"synthetic_test_evidence":true}')
    manifest = {'provenance_inputs': {'process.json': sha256(process.read_bytes()).hexdigest()},
                'cases': [{'case': 'unit', 'source': {'review': 'process.json', 'source_sha256': 'a'*64},
                           'numeric_atom_keys': {'0': {'anchors': [['P']], 'fit': [["O3'"]]}}}]}
    (tmp_path/'scan.json').write_text(json.dumps(manifest))
    np.savez(tmp_path/'numeric-clouds.npz', **{'unit-0-anchors': [[0., 0., 0.]], 'unit-0-fit': [[1., 0., 0.]]})
    catalog = catalog_for_table(tmp_path, root=tmp_path, table_id='synthetic')
    return catalog


def receipt(placement):
    return dict(engine='oxDNA', engine_version='test-only', subject_sha256=placement.subject_sha256,
                verdict='passed', protocol='synthetic fixture', scope='this exact synthetic subject only',
                conditions={'temperature_K': 300}, criteria={'test': True}, reviewer='test',
                recorded_at='2026-11-28', evidence={key: placement.process.model_dump() for key in
                    ('topology', 'configuration', 'input', 'trajectory', 'report', 'mapping')})


def test_existing_sources_are_unvalidated_and_catalog_does_not_rewrite_archive(tmp_path):
    catalog = fixture(tmp_path)
    before = (tmp_path/'numeric-clouds.npz').read_bytes()
    path = tmp_path/'sources.json'
    path.write_text(catalog.model_dump_json())
    loaded = load_catalog(path, root=tmp_path)
    assert loaded.candidates() == [('synthetic', 'unit-0')]
    assert loaded.candidates(engine='oxDNA') == []
    assert (tmp_path/'numeric-clouds.npz').read_bytes() == before


def test_receipts_are_bound_to_coordinates_and_all_evidence_files(tmp_path):
    catalog = fixture(tmp_path)
    data = catalog.model_dump()
    placement = catalog.tables[0].placements[0]
    record = receipt(placement)
    data['tables'][0]['placements'][0]['validations'] = [record]
    path = tmp_path/'sources.json'
    path.write_text(json.dumps(data))
    assert load_catalog(path, root=tmp_path).candidates(engine='oxDNA') == [('synthetic', 'unit-0')]
    record['subject_sha256'] = 'b'*64
    with pytest.raises(ValidationError, match='different placement'):
        Catalog.model_validate(data)
    record['subject_sha256'] = placement.subject_sha256
    del record['evidence']['mapping']
    with pytest.raises(ValidationError, match='mapping evidence'):
        Catalog.model_validate(data)
    (tmp_path/'process.json').write_text('changed evidence')
    with pytest.raises(ValueError, match='digest mismatch'):
        load_catalog(path, root=tmp_path)


def test_changed_numeric_subject_and_archive_are_rejected(tmp_path):
    catalog = fixture(tmp_path)
    data = catalog.model_dump()
    data['tables'][0]['placements'][0]['subject_sha256'] = 'c'*64
    path = tmp_path/'sources.json'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='validation subject'):
        load_catalog(path, root=tmp_path)
    path.write_text(catalog.model_dump_json())
    (tmp_path/'numeric-clouds.npz').write_bytes(b'changed')
    with pytest.raises(ValueError, match='digest mismatch'):
        load_catalog(path, root=tmp_path)


def test_multiple_sources_and_conflicting_evidence_cannot_promote_coarse_grained_output(tmp_path):
    catalog = fixture(tmp_path)
    data = catalog.model_dump()
    placement = data['tables'][0]['placements'][0]
    placement.update(origin='oxdna-relaxed', validations=[receipt(catalog.tables[0].placements[0])])
    with pytest.raises(ValidationError, match='recorded conversion'):
        Catalog.model_validate(data)
    placement['representation'] = 'oxdna-nucleotide-v1'
    assert Catalog.model_validate(data).candidates(engine='oxDNA') == []
    placement['representation'] = 'atomistic-nm-v1'
    placement['conversion'] = placement['process']
    assert Catalog.model_validate(data).candidates(engine='oxDNA')
    placement['validations'].append({**placement['validations'][0], 'verdict': 'failed'})
    assert Catalog.model_validate(data).candidates(engine='oxDNA') == []
    second = json.loads(json.dumps(data['tables'][0]))
    second['id'] = 'second-source'
    data['tables'].append(second)
    assert len(Catalog.model_validate(data).candidates()) == 2
    second['id'] = 'synthetic'
    with pytest.raises(ValidationError, match='Duplicate lookup'):
        Catalog.model_validate(data)


def test_evidence_cannot_escape_portable_root(tmp_path):
    catalog = fixture(tmp_path)
    with pytest.raises(ValueError, match='portable root'):
        catalog.tables[0].manifest.model_copy(update={'path': '../outside.json'}).verify(tmp_path)


def test_catalog_cannot_substitute_construction_provenance(tmp_path):
    catalog = fixture(tmp_path)
    data = catalog.model_dump()
    data['tables'][0]['placements'][0]['construction_sha256'] = 'd'*64
    path = tmp_path/'sources.json'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='archived provenance'):
        load_catalog(path, root=tmp_path)


def test_unvalidated_catalog_cannot_supply_an_oxdna_library(tmp_path):
    from experiments.corner_lookup_catalog import load_libraries
    catalog = fixture(tmp_path)
    path = tmp_path/'sources.json'
    path.write_text(catalog.model_dump_json())
    assert load_libraries(path, root=tmp_path, engine='oxDNA') == {}
