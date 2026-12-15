"""Detached Phase-Aware Miter authoring and edit previews."""

from contextvars import copy_context
from itertools import chain
from uuid import uuid4

from fastapi import HTTPException

from backend.api import corner_prepared, part_phase_miter_commands as miter, state
from backend.api.corner_preview_projection import display_topology
from backend.api.doc_context import requested_measured_positioning
from backend.api.feature_recording import record_feature
from backend.api.part_recipe_edit import prepare_change
from backend.core import phase_miter_honeycomb as hc
from backend.core.models import LatticeType
from backend.core.phase_miter_ports import port_intervals
from backend.core.deformation import deformed_helix_axes
from backend.core.design_geometry import (
    _apply_ovhg_rotations_to_axes,
    _compact_geometry_from_nucleotides,
    _geometry_for_design,
)
from backend.core.display_placement import measured_display_placement


def command_inputs(body, source):
    params = dict(body.model_dump(include=set(miter.Parameters.model_fields)),
                  operation_id=uuid4().hex, _proof_version=3)
    if source.lattice_type == LatticeType.HONEYCOMB:
        return dict(params, table_sha256=hc.DIGEST)
    return dict(params, table_sha256=miter.DIGEST, depth_sha256=miter.DEPTH_DIGEST)


def bind_placement(params, prefix, body, packet):
    """Bind an authoring request to the original bundle, including edits."""
    params = dict(params)
    params.pop("corrections", None)
    params.pop("transfers", None)
    if body.continuous:
        if params["_proof_version"] < 3:
            raise ValueError("Open legacy miters use 5° steps. Create a connected miter for continuous angles.")
        if params["assignment"] != "TT":
            raise ValueError("Continuous angles require unassigned or TT strands. Use 5° steps up to 150° for this sequence.")
        from backend.core.phase_miter_continuous import fit
        params["_proof_version"] = 5 if body.direction_deg else 4
        params["transfers"], packet["contact_advisory"] = fit(
            prefix, body.angle_deg, body.position_bp, prefix.lattice_type == LatticeType.HONEYCOMB, body.direction_deg)
    else:
        if params["_proof_version"] >= 4:
            params["_proof_version"] = 3
        if params["assignment"] == "adaptive":
            params["corrections"], packet["contacts"] = miter.fit_sequences(prefix, body)
    return params


def label(params):
    suffix = {1: "", 2: " · Connect staples"}.get(params["_proof_version"], " · Connect scaffold and staples")
    direction = f" toward {params['direction_deg']}°" if params['direction_deg'] else ""
    return f"Phase-Aware Miter {params['angle_deg']}°{direction} at {params['position_bp']} bp{suffix}"


def _component(candidate):
    records = _geometry_for_design(
        candidate, measured_positioning=measured_display_placement(requested_measured_positioning()),
        junction_balance=True)
    axes = deformed_helix_axes(candidate)
    _apply_ovhg_rotations_to_axes(candidate, axes, records)
    return dict(component_kind="corner-preview-dna", component_version=1, representation="native-full-v1",
                units="nm", display_topology=display_topology(candidate), seam_inserts=[],
                miter_regions={h.id: [h.phase_miter.moving, *chain.from_iterable(port_intervals(h))]
                               for h in candidate.helices if h.phase_miter},
                nucleotides_compact=_compact_geometry_from_nucleotides(records), helix_axes=axes)


def evaluate(source, owner, body, feature_id):
    """Bind corrections to the proven pre-cut bundle, never to the split live arms."""
    packet = {}
    result = {}

    def bind(kind, params, prefix):
        if kind != "phase-miter" or params["cluster_id"] != body.cluster_id:
            raise HTTPException(409, detail="Reopen the recorded Phase-Aware Miter.")
        assignment = miter.inspect_source(prefix, body.cluster_id, body.position_bp)
        result.update(assignment=assignment, unassigned=not any(s.sequence for s in prefix.strands))
        params = {**params, "assignment": assignment}
        params = bind_placement(params, prefix, body, packet)
        if body.continuous:
            outside = min(h.grid_pos[0] for h in prefix.helices)
            result["trim"] = []
            for h in prefix.helices:
                r, c = h.grid_pos
                fit = params["transfers"][h.id if body.direction_deg else str(2 * (r - outside) + (r + c) % 2)]
                result["trim"].append(dict(fixed=fit["fixed"], moving=fit["moving"],
                     scaffold=len(fit["scaffold"]), staple=len(fit["staple"])))
            result["contact_advisory"] = packet["contact_advisory"]
        if feature_id is not None:
            # Only the original axes are needed for subsequent slider guide frames.
            result["guide_source"] = dict(lattice_type=prefix.lattice_type.value, continuous=assignment == "TT" and params["_proof_version"] >= 3,
                helices=[h.model_dump(mode="json") for h in prefix.helices],
                cluster_transforms=[prefix.cluster_transforms[0].model_dump(mode="json")])
        return params

    if feature_id is None:
        params = bind("phase-miter", command_inputs(body, source), source)
        session = state._DesignSession(design=source)
        candidate, report, entry = copy_context().run(
            record_feature, session, "phase-miter", label(params), params,
            lambda design: miter.build(design, params))
        packet["feature_id"] = entry.id
    else:
        index = next((i for i, row in enumerate(source.feature_log) if row.id == feature_id), None)
        if index is None or getattr(source.feature_log[index], "op_kind", None) != "phase-miter":
            raise HTTPException(409, detail="The selected miter has changed. Reopen its editor.")
        original = source.feature_log[index]
        command = miter.Command.model_validate(original.params)
        if command.cluster_id != body.cluster_id:
            raise HTTPException(409, detail="Cannot change the cluster of a recorded miter.")
        candidate, report = prepare_change(
            source, source, index, lambda: None, input_binder=bind,
            params=body.model_dump(include={"position_bp", "angle_deg", "direction_deg"}))
        edited = candidate.feature_log[index]
        if original.label == label(original.params):
            candidate.feature_log[index] = edited.model_copy(update={"label": label(edited.params)})
        packet["feature_id"] = feature_id
        result["legacy_open"] = command.proof_version == 1
        result["legacy_scaffold_open"] = command.proof_version == 2
    packet["_validation"] = report
    if any(h.phase_miter and h.phase_miter.rigid_span for h in candidate.helices):
        from backend.core.phase_miter_transport import plane_pose

        frame, offset, (lo, hi) = plane_pose(candidate, body.position_bp)
        result["plane_pose"] = dict(rotation=frame.tolist(), offset=offset.tolist())
        if any(op.plane_a_bp < hi and op.plane_b_bp > lo for op in candidate.deformations):
            result["rigid_span"] = [lo, hi]
    component = _component(candidate)
    token = corner_prepared.retain(owner, body, feature_id, candidate, packet, assignment=result["assignment"])
    return dict(result, candidate=component, preview_token=token)
