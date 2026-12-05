"""Cheap unsupported-history detection; never replay or certify a part."""
from backend.api.part_proof_commands import dependencies
from backend.core.part_history_proof import command_rows


def history_support(design):
    root = design.recipe_root
    if root is None:
        return {"unsupported": True, "reason": "missing_recipe_root"}
    if root.version != 1:
        return {"unsupported": True, "reason": "unsupported_root_version"}
    try:
        for feature_id, kind, params in command_rows(design, 4000):
            if not dependencies(kind, params).known:
                return {"unsupported": True, "reason": "unsupported_command", "feature_id": feature_id}
    except (ValueError, TypeError, KeyError, AttributeError):
        return {"unsupported": True, "reason": "invalid_history"}
    # Supported contracts are not evidence that the saved state reproduces.
    return {"unsupported": False, "verified": False}
