"""Join regeneration uses recorded sites and bridge identity, not preview state."""


def is_cluster_corner(params):
    """Opposed Corner refinement rows; end-to-end corner-style rows use ports."""
    return params.get("method") == "corner" and "fixed_cluster_id" in params and params.get("mode") != "free"


def build(design, params):
    if params.get("method") == "brace":
        from backend.api.part_brace import replay
        from backend.core.cluster_reconcile import MutationReport
        result, details = replay(design, params)
        return result, MutationReport(new_helix_origins=details["arm_origins"])
    if params.get("method") == "phase_join":
        from backend.api.part_phase_join import replay
        from backend.core.cluster_reconcile import MutationReport
        result, details = replay(design, params)
        return result, MutationReport(new_helix_origins=details["arm_origins"])
    if params.get("method") == "end_to_side":
        from backend.core.join_end_side import EndSideJoinRequest, propose_end_side
        from backend.core.cluster_reconcile import MutationReport
        values = {k: v for k, v in params.items() if k in EndSideJoinRequest.model_fields}
        values.setdefault("algorithm_version", 1)
        values.update(expected_design_id=design.id, expected_revision=0, preview_token=None)
        result, _ = propose_end_side(design, values, identity_seed=params["bridge_identity_seed"])
        return result, MutationReport()
    if params.get("method") == "corner_t":
        from backend.core.cluster_join_t import TCornerJoinRequest, propose_t_join
        from backend.core.cluster_reconcile import MutationReport
        values = {k: v for k, v in params.items() if k in TCornerJoinRequest.model_fields}
        values.update(expected_design_id=design.id, expected_revision=0, preview_token=None)
        result, _ = propose_t_join(design, values, identity_seed=params["bridge_identity_seed"])
        return result, MutationReport()
    if is_cluster_corner(params):
        from backend.core.cluster_join_corner import CornerJoinRequest, propose_corner_join
        from backend.core.cluster_reconcile import MutationReport
        values = {k: v for k, v in params.items() if k in CornerJoinRequest.model_fields}
        values.setdefault("algorithm_version", 1)
        values.update(expected_design_id=design.id, expected_revision=0, preview_token=None)
        result, _ = propose_corner_join(design, values, identity_seed=params["bridge_identity_seed"])
        return result, MutationReport()
    from backend.core.cluster_join import ClusterJoinRequest, propose_cluster_join
    from backend.core.cluster_join_free import (
        FreeClusterJoinRequest,
        propose_free_cluster_join,
    )
    from backend.core.cluster_reconcile import MutationReport

    values = {
        k: v
        for k, v in params.items()
        if k not in {"_proof_version", "bridge_identity_seed", "flexible_choices"}
    }
    # These guards protect live publication; the isolated candidate has its own
    # identity. Neither a preview hash nor the recorded revision supplies geometry.
    values.update(expected_design_id=design.id, expected_revision=0, preview_token=None)
    schema, builder = (
        (ClusterJoinRequest, propose_cluster_join)
        if "first" in values
        else (FreeClusterJoinRequest, propose_free_cluster_join)
    )
    updated, report = builder(
        design,
        schema.model_validate(values),
        identity_seed=params["bridge_identity_seed"],
    )
    from backend.core.part_flexible_choices import apply_flexible_choices

    updated = apply_flexible_choices(updated, params.get("flexible_choices"))
    return updated, MutationReport(
        new_helix_origins={
            b["helix_id"]: None for b in report["bridges"] if "helix_id" in b and not b.get("seam")
        }
    )
