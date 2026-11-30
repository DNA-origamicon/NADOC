"""Autocrossover must never nick scaffold on non-default lattice rails."""
import uuid
from backend.api.generated_history import GeneratedHistory
from backend.api.part_corner_join_commands import CornerJoinSettings
from backend.api.part_proof_commands import execute
from backend.api.part_section_commands import compile_seed_params
from backend.api.crud import _place_auto_crossovers
from backend.core.part_history_contract import create_empty_part


def test_opposite_rail_scaffolds_are_not_nicked_or_crossed():
    history = GeneratedHistory(create_empty_part('Opposite rail regression', 'SQUARE'), CornerJoinSettings())
    def step(kind, params):
        params = {'_proof_version': 1, **params}
        before = history.design
        after = execute(kind, before, params)
        history.record(before, after, kind, kind, params, str(len(before.feature_log)), scoped=False)
    step('independent-section-seed', compile_seed_params(
        {'cells': [[0, 0], [0, 1], [1, 0], [1, 1]], 'length_bp': 96}, 0, uuid.uuid4()))
    swapped = {h.id for h in history.design.helices if h.grid_pos[0] == 1}
    for strand in list(history.design.strands):
        if strand.domains[0].helix_id in swapped:
            step('strand-update', {'strand_id': strand.id,
                'strand_type': 'staple' if strand.is_scaffold else 'scaffold',
                'domains': [d.model_dump(mode='json') for d in strand.domains]})
    before = history.design
    result, report = _place_auto_crossovers(before)
    assert report['placed'] > 0  # Ordinary staple routing still runs.
    assert result.scaffolds() == before.scaffolds()
    scaffold_sites = {(d.helix_id, bp, d.direction)
        for s in before.scaffolds() for d in s.domains
        for bp in range(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp) + 1)}
    assert all((h.helix_id, h.index, h.strand) not in scaffold_sites
               for x in result.crossovers for h in (x.half_a, x.half_b))
