"""Corner display follows the same partial-refresh contract as straight parts."""
import json

from backend.api import crud, corner_background
from backend.core.part_history_contract import create_empty_part


def test_partial_corner_response_preserves_unrequested_viewer_helices(monkeypatch):
    design = create_empty_part('response-contract', 'HONEYCOMB')
    monkeypatch.setattr(crud.design_state, 'get_or_404', lambda: design)
    records = [{'helix_id': 'changed'}, {'helix_id': 'retained'}]
    monkeypatch.setattr(corner_background, 'display', lambda _, **kwargs: {
        'nucleotides': records, 'helix_axes': [],
    })
    response = crud.get_geometry(apply_deformations=True, helix_ids='changed', measured_positioning=True)
    partial = json.loads(response.body)
    assert partial['partial_geometry'] is True
    assert partial['changed_helix_ids'] == ['changed']
    assert partial['nucleotides'] == records[:1]
    response = crud.get_geometry(apply_deformations=True, helix_ids=None, measured_positioning=True)
    full = json.loads(response.body)
    assert not full.get('partial_geometry')
    assert full['nucleotides'] == records
