"""Captured jobs retain the native rename process without trusting snapshots."""
import pytest

from backend.core.document_operations import record
from backend.core.part_verification_capture import capture
from backend.core.part_capture_inputs import CaptureLimit
from backend.core.part_history_contract import assess_part_history
from backend.api.part_proof_commands import execute, dependencies
from tests.test_agent_structure_guard import part


def renamed_part():
    before = part().design
    renamed = before.model_copy(update={'metadata': before.metadata.model_copy(update={'name': 'Saved copy'})})
    return record(before, renamed, 'document-metadata', {
        'before': {'name': before.metadata.name}, 'changes': {'name': 'Saved copy'}})


def test_captured_rename_independently_replays_and_is_isolated():
    source = renamed_part()
    source.feature_log[0].design_snapshot_gz_b64 = 'not proof'
    captured = capture(source, preserve_entry_types=True, seconds=1)
    assert captured.document_history == source.document_history
    assert not captured.feature_log[0].design_snapshot_gz_b64
    proof = assess_part_history(captured, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    captured.document_history[0].params['changes']['name'] = 'tampered'
    assert source.document_history[0].params['changes']['name'] == 'Saved copy'
    assert assess_part_history(captured, execute=execute, dependencies=dependencies)['status'] != 'verified'


def test_document_operation_inputs_remain_byte_bounded():
    source = renamed_part()
    source.document_history[0].params['changes']['description'] = 'x' * 200000
    with pytest.raises(CaptureLimit):
        capture(source, max_bytes=100000, seconds=1)
