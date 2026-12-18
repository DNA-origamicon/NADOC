"""A further full-depth rail on an already joined planar rim."""

from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.phase_miter_ports import port_intervals
from backend.core.topology_integrity import (
    domain_order_errors,
    occupancy_errors,
    junction_errors,
)


def basis(design, body):
    from backend.core.brace import BraceSite, _arm

    clusters = {c.id: c for c in design.cluster_transforms}
    if body.moving_cluster_id not in clusters or body.fixed_cluster_id not in clusters:
        raise ValueError("Choose the curved host and an independent straight rail.")
    host, stem = clusters[body.fixed_cluster_id], clusters[body.moving_cluster_id]
    from backend.core.cluster_join import _scope_reason

    reason = _scope_reason(design, stem)
    if reason:
        raise ValueError(reason)
    if any(
        h.loop_skips or h.bp_start or (h.phase_miter and not h.phase_miter_right)
        for h in design.helices
        if h.id in host.helix_ids
    ):
        raise ValueError("Select a full-length rim without loops or skips.")
    ids = set(stem.helix_ids)
    if ids.intersection(host.helix_ids) or any(
        s.circular or len(s.domains) != 1
        for s in design.strands
        if any(d.helix_id in ids for d in s.domains)
    ):
        raise ValueError("Choose an independent, unrouted straight rail.")
    arm = _arm(
        design,
        BraceSite(
            cluster_id=host.id,
            side_face=body.side_face,
            attachment_bp=body.attachment_bp,
        ),
        0,
    )
    if any(not f.id.startswith("phase-zero-") or ids.intersection(
        (f.three_prime_helix_id,f.five_prime_helix_id)
    ) for f in design.forced_ligations):
        raise ValueError("Choose an independent rail and an unrouted rim.")
    return design.model_copy(
        update=dict(
            forced_ligations=[],
            helices=arm.axes + [h for h in design.helices if h.id in ids],
            strands=arm.tracks
            + [s for s in design.strands if s.domains[0].helix_id in ids],
            cluster_transforms=[host, stem],
        )
    )


def compose(design, local, plan, seed, bp):
    from backend.core.brace_tracks import _paths
    from backend.core.brace_hosts import curved_bonds

    host = set(plan.host.helix_ids)
    stem = set(plan.stem.helix_ids)
    axes = []
    for h in design.helices:
        if h.id in stem:
            h = local.find_helix(h.id)
        elif h.id in host:
            fitted = local.find_helix(h.id)
            if fitted.phase_miter:
                if h.phase_miter:
                    lo, hi = (p.paired.root_bp for p in fitted.miter_lanes)
                    if not h.phase_miter_right or any(
                        lo <= b and a <= hi for a, b in port_intervals(h)
                    ):
                        raise ValueError("The new rail overlaps an earlier corner.")
                    h = h.model_copy(
                        update=dict(brace_ports=h.brace_ports + fitted.miter_lanes)
                    )
                else:
                    h = fitted
        axes.append(h)
    # Both stem and host already belong to the document. Only the fresh rail
    # and locally split host tracks are replaced. Keep every old linkage.
    strands, _ = _paths(
        design,
        host | stem,
        (),
        [local],
        seed,
        True,
        True,
        [bp],
        fresh=stem,
    )
    result = design.model_copy(
        update=dict(
            forced_ligations=[*design.forced_ligations,*local.forced_ligations],
            helices=axes,
            strands=strands,
            cluster_transforms=[
                local.cluster_transforms[1] if c.id == plan.stem.id else c
                for c in design.cluster_transforms
            ],
        )
    )
    expected = backbone_continuation_edges(design) | backbone_continuation_edges(local)
    if backbone_continuation_edges(result) != expected:
        raise ValueError("A previous Join would be disconnected.")
    for check in (domain_order_errors, occupancy_errors, junction_errors):
        errors = check(result)
        if errors:
            raise ValueError(f"Invalid rail connection. {errors[0]}")
    if plan.depth == 0:
        return result
    bonds = curved_bonds(result, stem)
    if (
        not bonds
        or bonds["count"] != len(stem) * 2
        or not 0.1606999 < bonds["min_nm"] <= bonds["max_nm"] < 0.1607001
    ):
        raise ValueError("The added rail failed chemical closure.")
    return result
