"""
API layer — auto-scaffold *routing* variant endpoints (extracted from crud.py).

This module hosts the one-click scaffold auto-routing commands — each computes a
Hamiltonian path through the scaffold helices and places the crossovers/seams
for a particular polymerization/seam strategy, under a single feature-log entry:

  POST /design/auto-scaffold-seamed       — seam + near-ends + far-ends (HJ seam)
  POST /design/auto-scaffold-matched      — like seamed, far face = translate of near (blunt-end stacking)
  POST /design/auto-scaffold-seamless     — one end crossover per helix pair (zig-zag)
  POST /design/route-for-polymerization   — fill bare scaffold ends with connector + bridging staples

One reason to change: the set of auto-routing strategies NADOC offers. These
sit under crud.py's ``# ── Sequence assignment endpoints`` banner only by
adjacency — they place crossovers/seams (topology routing), NOT sequences. The
actual sequence-assignment + full-autostaple routes (which DO touch sequences)
stay in crud.py.

The shared response helper ``_design_response_with_geometry`` stays in crud.py
(used by 100+ routes) and is imported back here — same shared-kernel convention
as routes_clusters.py / routes_camera_poses.py. The routing algorithms live in
``backend/core/{seamed_router,seamless_router,polymer_router}.py`` and are
imported function-locally inside each handler exactly as before.

URLs are unchanged from their previous home in crud.py. Mounting is done in
``backend/api/main.py`` via ``app.include_router(...)``.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Literal
from uuid import uuid4

from backend.api import state as design_state

# Shared response helper used by 100+ crud.py routes; it stays in crud.py and is
# imported back here (same convention as routes_clusters.py / routes_camera_poses.py).
from backend.api.crud import _design_response_with_geometry

router = APIRouter()


class RoutingConfirmation(BaseModel):
    expected_design_id: str | None = None
    expected_revision: int | None = None
    history_seed: str | None = None
    revolute_only: bool = False


def _routing_params(kind, design, seed=None):
    params = {"history_seed": seed or str(uuid4())}
    if kind.startswith("auto-scaffold"):
        params.update(inherit_scaffold_end_deformations=1, revolute_periodic=1)
    if kind in {"auto-scaffold-seamed", "auto-scaffold-seamless"}:
        from backend.core.corner_scaffold_policy import native_corner_links
        links = native_corner_links(design)
        has_corner = any(h.phase_miter for h in design.helices) or (
            links and native_corner_links(design, include_joins=False))
        version = 2 if has_corner else 1
        if (kind == "auto-scaffold-seamed" and design.lattice_type.value == "HONEYCOMB"
                and any(h.phase_miter_right for h in design.helices)):
            version = 3
        elif kind == "auto-scaffold-seamed" and any(h.brace_ports for h in design.helices):
            version = 4
        if kind == "auto-scaffold-seamed":
            from backend.core.revolute_scaffold import full_revolutes
            if any(len(op.affected_helix_ids) < len(design.helices) for op in full_revolutes(design)):
                version = 5
        params.update(connection_routing=version, corner_routing=7, corner_connection_ids=[link.id for link in links])
        from backend.api.part_scaffold_join_geometry import honeycomb_join_groups
        if honeycomb_join_groups(design) is not None:
            params.update(join_geometry_validation=1, join_corner_preservation=1)
    return params


@router.post("/design/auto-scaffold-preview")
def preview_auto_scaffold(mode: Literal["seamed", "seamless"] = "seamed"):
    from backend.api.part_auto_commands import scaffold
    design, revision = design_state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design")
    kind = "auto-scaffold-" + mode
    params = _routing_params(kind, design)
    try:
        _, result = scaffold(kind, design, **params)
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    return {"revolute_adjustments": getattr(result, "revolute_adjustments", []),
            "confirmation": {"expected_design_id": design.id, "expected_revision": revision,
                             "history_seed": params["history_seed"]}}


def _run_auto_scaffold_with_feature_log(
    op_kind: str,
    label: str,
    params: dict,
    confirmation: RoutingConfirmation | None = None,
):
    """Shared helper: run an auto-scaffold variant under mutate_with_feature_log,
    threading the algorithm's `result` object back out via a closure.

    `runner(design)` must return ``(updated_design, result)``. If ``result.valid``
    is False, raises HTTPException 422.
    """
    confirmation = confirmation or RoutingConfirmation()
    params = {**params, **_routing_params(op_kind, design_state.get_or_404(), confirmation.history_seed)}
    if confirmation.revolute_only and op_kind == "route-for-polymerization":
        params["revolute_only"] = True
    holder: dict = {}

    def _fn(d):
        if confirmation.expected_design_id is not None and d.id != confirmation.expected_design_id:
            raise HTTPException(409, detail="Active design changed; run routing again.")
        try:
            from backend.api.part_auto_commands import scaffold
            updated, result = scaffold(op_kind, d, history_seed=params["history_seed"],
                                       inherit_scaffold_end_deformations=params.get("inherit_scaffold_end_deformations", 0),
                                       corner_routing=params.get("corner_routing", 0),
                                       connection_routing=params.get("connection_routing", 0),
                                       corner_connection_ids=params.get("corner_connection_ids"),
                                       revolute_periodic=params.get("revolute_periodic", 0),
                                       revolute_only=params.get("revolute_only", False),
                                       join_geometry_validation=params.get("join_geometry_validation", 0),
                                       join_corner_preservation=params.get("join_corner_preservation", 0))
            if updated.flexible_connections:
                from backend.core.part_flexible_choices import capture_flexible_choices

                params["flexible_choices"] = capture_flexible_choices(updated)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        holder["result"] = result
        return updated

    updated, report, _entry = design_state.mutate_with_feature_log(
        op_kind=op_kind,
        label=label,
        params=params,
        fn=_fn,
        expected_revision=confirmation.expected_revision,
    )
    return updated, report, holder["result"]


def _guard_seamed_routable(errors_fn) -> None:
    """Refuse a seamed/matched route (422) that would fragment into a disjoint
    scaffold — an odd-helix group or a shape with no continuous crossover path.

    Runs on the LIVE design BEFORE any state mutation, so a refused route leaves
    the design (and its feature log) untouched; the frontend surfaces ``detail``
    as a toast.  ``errors_fn`` is ``seamed_router.seamed_routability_errors``.
    """
    errs = errors_fn(design_state.get_or_404())
    if errs:
        raise HTTPException(status_code=422, detail="; ".join(errs))


@router.post("/design/auto-scaffold-seamed", status_code=200)
def auto_scaffold_seamed_endpoint(body: RoutingConfirmation | None = None) -> dict:
    """Seamed scaffold routing: Create Seam + Create Near Ends + Create Far Ends atomically.

    Computes the Hamiltonian path through scaffold helices, places Holliday-junction
    seam crossovers at interior pairs, extends and connects the near (-lo) face, then
    extends and connects the far (+hi) face.  All three phases share one snapshot.
    """
    from backend.core.seamed_router import (
        seamed_routability_errors,
    )

    _guard_seamed_routable(seamed_routability_errors)

    updated, report, result = _run_auto_scaffold_with_feature_log(
        op_kind="auto-scaffold-seamed",
        label="Auto-scaffold (seamed)",
        params={},
        confirmation=body,
    )
    resp = _design_response_with_geometry(updated, report)
    resp["warnings"] = result.warnings
    resp["seam_xovers"] = result.seam_xovers
    resp["revolute_adjustments"] = getattr(result, 'revolute_adjustments', [])
    resp["near_end_xovers"] = result.near_end_xovers
    resp["far_end_xovers"] = result.far_end_xovers
    return resp


@router.post("/design/auto-scaffold-matched", status_code=200)
def auto_scaffold_matched_endpoint(body: RoutingConfirmation | None = None) -> dict:
    """Matched-ends scaffold routing for blunt-end end-to-end polymerization.

    Like seamed routing, but the far (+hi) face is made an exact translate of the
    near (-lo) face by one repeat period (a whole multiple of the lattice
    crossover period), so identical copies stack end-to-end: every helix's far
    cap lands on the next copy's near cap.  Seam marking + sequence assignment
    stay with the existing periodic tools.
    """
    from backend.core.seamed_router import (
        seamed_routability_errors,
    )

    _guard_seamed_routable(seamed_routability_errors)

    updated, report, result = _run_auto_scaffold_with_feature_log(
        op_kind="auto-scaffold-matched",
        label="Auto-scaffold (matched ends)",
        params={},
        confirmation=body,
    )
    resp = _design_response_with_geometry(updated, report)
    resp["warnings"] = result.warnings
    resp["revolute_adjustments"] = getattr(result, 'revolute_adjustments', [])
    resp["seam_xovers"] = result.seam_xovers
    resp["near_end_xovers"] = result.near_end_xovers
    resp["far_end_xovers"] = result.far_end_xovers
    return resp


@router.post("/design/auto-scaffold-seamless", status_code=200)
def auto_scaffold_seamless_endpoint(body: RoutingConfirmation | None = None) -> dict:
    """Seamless scaffold cycle with one buried nick, warning if closure fails.

    Searches for a Hamiltonian cycle through scaffold helices, places HJ bridges
    between coverage-signature groups (multi-section designs like dumbbells),
    then places a single end crossover per within-group adjacent pair,
    alternating hi/lo face based on helix parity.
    """

    updated, report, result = _run_auto_scaffold_with_feature_log(
        op_kind="auto-scaffold-seamless",
        label="Auto-scaffold (seamless)",
        params={},
        confirmation=body,
    )
    resp = _design_response_with_geometry(updated, report)
    resp["warnings"] = result.warnings
    resp["end_xovers"] = result.end_xovers
    resp["bridge_xovers"] = result.bridge_xovers
    return resp


@router.post("/design/route-for-polymerization", status_code=200)
def route_for_polymerization_endpoint(body: RoutingConfirmation | None = None) -> dict:
    """Route bare scaffold ends for end-to-end polymerization.

    Fills the single-stranded scaffold left at the two terminal faces with one
    fixed connector staple per bare run, then stitches each face-helix's two
    connectors into a bridging staple across a periodic boundary (exactly one
    flagged ``is_periodic_seam`` so the part becomes Polymerize-Periodic
    eligible and its far face is a translate of its near face).

    Non-blocking: warns (rather than fails) when no Autoscaffold op was run or a
    helix lacks an unpaired end. Hard-errors (422) only when there is nothing to
    route at all.
    """

    updated, report, result = _run_auto_scaffold_with_feature_log(
        op_kind="route-for-polymerization",
        label="Route for polymerization",
        params={},
        confirmation=body,
    )
    resp = _design_response_with_geometry(updated, report)
    resp["warnings"] = result.warnings
    resp["connector_strand_ids"] = result.new_connector_strand_ids
    resp["seam_ligation_ids"] = result.seam_ligation_ids
    resp["principal_seam_id"] = result.principal_seam_id
    return resp
