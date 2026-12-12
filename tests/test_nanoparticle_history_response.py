"""Reverting a fitted NP must restore its entire corona, then undo coherently."""
import pytest

from backend.api.crud import _design_replace_response
from backend.core.validator import validate_design
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_attachment_revert_and_undo_send_complete_authoritative_carriers():
    before, selections = source(2)
    target, strand = selections[0]
    attached = append_fit(before, 'nanoparticle-attach-overhang',
                          {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
    for previous, current in ((attached, before), (before, attached)):
        packet = _design_replace_response(previous, current, validate_design(current))
        assert not packet.get('partial_geometry')
        assert not packet.get('geometry_unchanged')
        assert 'diff_kind' not in packet
        assert packet['nucleotides']
        carriers = {r.helix_id for c in current.nanoparticle_conjugations for r in c.surface_strands}
        assert carriers <= {n['helix_id'] for n in packet['nucleotides']}
        for n in packet['nucleotides']:
            assert len(n['slab_position']) == 3
            assert len(n['slab_quaternion']) == 4
            assert n['placement_source']
