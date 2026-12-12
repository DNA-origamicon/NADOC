"""Small selected patterns must not multiply unrelated DNA in replay admission."""
import pytest

from backend.api.part_proof_commands import execute, dependencies
from backend.core.models import Design, SnapshotLogEntry
from backend.core.part_history_contract import assess_part_history
from tests.test_group_organization_history import _append, _poison
from tests.test_linear_pattern_selections import native_period_source, SEED


@pytest.mark.parametrize('kind', ['overhang', 'nanoparticle'])
def test_selected_pattern_replays_beyond_obsolete_whole_model_estimate(kind):
    source = native_period_source(length_bp=2400, periods=12)
    if kind == 'nanoparticle':
        source = _append(source, SnapshotLogEntry(id='particle', op_kind='nanoparticle-create',
            label='Create particle', params={'_proof_version': 1, 'nanoparticle_version': 1,
                'nanoparticle_id': 'gold', 'diameter_nm': 10.0}))
    params = dict(instances=12, spacing=10.5, direction='Z', history_seed=SEED, _proof_version=1)
    if kind == 'overhang':
        params.update(next_helical_period=True, overhang_ids=[o.id for o in source.overhangs])
    else:
        params['nanoparticle_ids'] = ['gold']
    assert sum(h.length_bp for h in source.helices) * params['instances'] > 50_000
    before = source.model_dump_json()
    result = _append(source, SnapshotLogEntry(id='pattern', op_kind='linear-pattern', label='Pattern', params=params))
    assert source.model_dump_json() == before
    assert len(result.overhangs) == (24 if kind == 'overhang' else 2)
    assert len(result.nanoparticles) == (12 if kind == 'nanoparticle' else 0)
    reopened = Design.model_validate_json(result.model_dump_json())
    # Saved outputs must not substitute for executing the entire recorded recipe.
    report = assess_part_history(_poison(reopened), execute=execute, dependencies=dependencies)
    assert report['status'] == 'verified', report
    assert report['native_editable'] is True
