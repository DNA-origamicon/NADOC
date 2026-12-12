import pytest

from backend.core.incremental_validation import ValidationLedger
from backend.core.part_dependencies import Dependencies, Resource

pytestmark = pytest.mark.headless
A, B = Resource('strand', 'a'), Resource('strand', 'b')


def capture(ledger, reads=frozenset({A}), implementation='1'):
    return ledger.capture('sequence-length', implementation, A, reads)


def test_background_result_survives_unrelated_edit_but_not_changed_input():
    ledger = ValidationLedger(7)
    pending = capture(ledger)
    ledger.advance(7, 8, Dependencies(writes=frozenset({B})))
    assert ledger.publish(pending, ('length mismatch',))
    assert ledger.reuse(capture(ledger)).issues == ('length mismatch',)
    ledger.advance(8, 9, Dependencies(writes=frozenset({A})))
    assert not ledger.publish(pending, ())
    assert ledger.reuse(capture(ledger)) is None


@pytest.mark.parametrize('changes', [Dependencies(known=False), Dependencies(barrier=True)])
def test_unknown_or_global_edit_invalidates_every_check(changes):
    ledger = ValidationLedger(0)
    pending = capture(ledger)
    assert ledger.publish(pending, ())
    ledger.advance(0, 1, changes)
    assert not ledger.publish(pending, ())
    assert ledger.reuse(capture(ledger)) is None


def test_document_lifetime_rule_and_read_set_are_isolated():
    ledger = ValidationLedger(0)
    assert ledger.publish(capture(ledger), ())
    assert not ValidationLedger(0).publish(capture(ledger), ())
    assert ledger.reuse(capture(ledger, implementation='2')) is None
    assert ledger.reuse(capture(ledger, frozenset({A, B}))) is None


def test_absence_query_depends_on_membership_bucket_and_delete_recreate():
    ledger = ValidationLedger(0)
    bucket = Resource('occupancy-bucket', 'region')
    old = capture(ledger, frozenset({bucket}))
    assert ledger.publish(old, ())
    ledger.advance(0, 1, Dependencies(writes=frozenset({bucket, B})))
    assert not ledger.publish(old, ())
    ledger.advance(1, 2, Dependencies(writes=frozenset({bucket, B})))
    assert not ledger.publish(old, ())


def test_revision_mismatch_is_atomic_and_eviction_only_requires_rechecking():
    ledger = ValidationLedger(3, capacity=1)
    original = capture(ledger)
    assert ledger.publish(original, ())
    with pytest.raises(ValueError, match='revision mismatch'):
        ledger.advance(2, 4, Dependencies(writes=frozenset({A})))
    assert ledger.reuse(capture(ledger)) is not None
    other = ledger.capture('sequence-length', '1', B, frozenset({B}))
    assert ledger.publish(other, ())
    assert ledger.reuse(capture(ledger)) is None
    assert ledger.publish(capture(ledger), ())
    assert ledger.reuse(capture(ledger)) is not None
