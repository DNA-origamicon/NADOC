import pytest

from backend.core.attachment_geometry_dependencies import attachment_geometry_change
from backend.core.design_geometry import fitting_geometry, _geometry_for_helices
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit

pytestmark = [pytest.mark.headless, pytest.mark.slow]


@pytest.fixture(scope='module')
def attachment():
    before, selections = source(2)
    target, strand = selections[0]
    after = append_fit(before, 'nanoparticle-attach-overhang',
                       {'nanoparticle_id': 'gold', 'overhang_id': target, 'strand_id': strand})
    return before, after


@pytest.mark.parametrize('reverse', [False, True])
def test_forward_and_inverse_scope_reproduces_every_native_geometry_record(attachment, reverse):
    before, after = attachment[::-1] if reverse else attachment
    change = attachment_geometry_change(before, after)
    assert change is not None
    assert change.dependencies.barrier  # not a local validation proof
    for d in (before, after):
        carriers = {r.helix_id for c in d.nanoparticle_conjugations
                    if c.nanoparticle_id in change.owners for r in c.surface_strands}
        assert carriers <= change.helices
    key = lambda n: (n['helix_id'], n['bp_index'], n['direction'], n.get('copy_k', 0))
    expected = {key(n): n for n in fitting_geometry(after)}
    retained = [n for n in fitting_geometry(before) if n['helix_id'] not in change.helices]
    retained.extend(_geometry_for_helices(after, change.helices))
    assert {key(n): n for n in retained} == expected


def test_unrelated_global_change_or_document_switch_requires_full_geometry(attachment):
    before, after = attachment
    assert attachment_geometry_change(before, after.model_copy(update={'id': 'other'})) is None
    assert attachment_geometry_change(before, after.model_copy(update={'active_loadout_id': 'other'})) is None
    metadata = after.metadata.model_copy(update={'name': 'changed'})
    assert attachment_geometry_change(before, after.model_copy(update={'metadata': metadata})) is None
    assert attachment_geometry_change(before, before) is None
