"""Independent audit reuses execution, never a saved output or receipt verdict."""
from copy import deepcopy

import pytest

from backend.api.part_proof_commands import execute
from backend.core.document_operations import recipe_inputs
from experiments.recorded_review_process import ProcessRequired
from scripts.agent_document_audit import _replay_input
from tests.test_agent_structure_guard import part


def test_document_input_cache_reuses_execution_but_checks_changed_receipts():
    design = part().design
    source = recipe_inputs(design)
    calls = []

    def counted(kind, before, params):
        calls.append(kind)
        return execute(kind, before, params)

    cache = {}
    _replay_input(source, [], design, counted, cache)
    count = len(calls)
    assert count == len(source['commands'])
    _replay_input(deepcopy(source), [], design, counted, cache)
    assert len(calls) == count
    bad = deepcopy(source)
    bad['state_sha256'] = '0' * 64
    with pytest.raises(ProcessRequired, match='does not independently reproduce'):
        _replay_input(bad, [], design, counted, cache)
    with pytest.raises(ProcessRequired, match='does not independently reproduce'):
        _replay_input(source, [{'before': {'name': design.metadata.name}, 'changes': {'name': 'Unrecorded'}}], design, counted, cache)
