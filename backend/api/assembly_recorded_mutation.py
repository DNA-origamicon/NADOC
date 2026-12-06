"""Record a complete in-memory user command after all derived updates finish."""

from backend.api import assembly_state
from backend.api.assembly_history_transaction import apply_history_change


def apply_recorded_change(evaluate, *, op_kind, label, params):
    return apply_recorded_changes([dict(evaluate=evaluate, op_kind=op_kind, label=label, params=params)])


def apply_recorded_changes(changes, *, source=None, expected_revision=None):
    """Compose ordinary recorded commands inside one atomic undo boundary."""
    from backend.api.assembly import _apply_assembly_mutation_with_feature_log

    def record(change):
        source = assembly_state.get_or_404()
        assembly_state.set_assembly_silent(source.model_copy(deep=True))
        change["evaluate"]()
        candidate = assembly_state.get_or_404()
        assembly_state.set_assembly_silent(source)
        _apply_assembly_mutation_with_feature_log(
            candidate, op_kind=change["op_kind"], label=change["label"], params=change["params"],
        )

    def evaluate_all():
        for change in changes:
            record(change)

    return apply_history_change(evaluate_all, source=source, expected_revision=expected_revision)
