"""Isolated proof inputs; optional budgets belong to the caller, not file size."""

from backend.core.part_capture_inputs import CaptureLimit as CaptureLimit, visit_inputs


def capture(design, *, max_nodes=None, max_bytes=None, seconds=None,
            preserve_entry_types=False, atom_copies=None, model_copies=None):
    """Caller owns the state lock; every mutable input remains isolated.

    Recovery payloads and display/physical data are excluded. Immutable strings
    are shared but charged. Time is checked at object boundaries, not a hard
    real-time guarantee. Private candidate admission uses the same accounting
    without constructing another isolated graph.
    """
    return visit_inputs(design, max_nodes=max_nodes, max_bytes=max_bytes, seconds=seconds,
                        preserve_entry_types=preserve_entry_types, copy_inputs=True, atom_copies=atom_copies,
                        model_copies=model_copies)


def admit(design, *, max_nodes=None, max_bytes=None, preserve_entry_types=False):
    """Check resource bounds of an already-private candidate without copying.

    This is not source isolation or validation, and grants no proof certificate.
    No independent time limit is imposed on private admission. Live input must
    still go through capture under its host lock before native preparation.
    """
    visit_inputs(design, max_nodes=max_nodes, max_bytes=max_bytes, seconds=None,
                 preserve_entry_types=preserve_entry_types, copy_inputs=False)
