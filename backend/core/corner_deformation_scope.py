"""Selection protection for solved Corner junctions, in absolute bp coordinates."""

from collections import defaultdict

CORNER_MESSAGE = (
    "Bend and Twist cannot operate on a cluster with a corner. "
    "Separate the cluster or apply Bend or Twist before creating the corner."
)


def corner_spans(design):
    """Inclusive protected intervals. Use live ports, even after regrouping or nicks.

    A phase-aware arm owns the duplex anchor through its last fitted base.
    Transported corners also reserve the common rigid interval across lanes.
    Routed Corner stores the cut as explicit seams between two indexed paths.
    """
    spans = {}
    routed = defaultdict(list)
    for h in design.helices:
        lane = h.phase_miter
        if lane and not lane.paired:
            from backend.core.phase_miter_ports import port_bounds

            lo, hi = port_bounds(h)
            if lane.rigid_span:
                lo = min(lo, lane.rigid_span[0])
                hi = max(hi, lane.rigid_span[1])
            spans[h.id] = (lo, hi)
        frame = h.lattice_frame_id or ""
        for marker in (":incoming-frame:", ":outgoing-frame:"):
            if marker in frame:
                routed[frame.rsplit(marker, 1)[0]].append(h)
                break

    if routed:
        anchors = defaultdict(list)
        for seam in design.forced_ligations:
            owner, marker, _ = seam.id.rpartition(":seam:")
            if marker and owner in routed:
                anchors[owner].extend((seam.three_prime_bp, seam.five_prime_bp))
        for owner, helices in routed.items():
            points = anchors[owner]
            span = (min(points), max(points)) if points else None
            for h in helices:
                # If an older part lacks the seam records, keep its arm protected.
                spans[h.id] = span or (h.bp_start, h.bp_start + h.length_bp - 1)
    return spans


def touches_corner(design, helix_ids, ranges):
    """Test selection membership, independent of where the two planes are set."""
    spans = corner_spans(design)
    if not spans:
        return False
    if ranges is None:
        return not helix_ids or not spans.keys().isdisjoint(helix_ids)
    for member in ranges:
        span = spans.get(member.helix_id)
        if span and member.start_bp <= span[1] and member.end_bp >= span[0]:
            return True
    return False


def separated_targets(design, cluster_ids):
    """Preserve an exact selection when a caller only supplied placement IDs."""
    if not cluster_ids:
        return None
    groups = [c for c in design.cluster_transforms if c.id in cluster_ids]
    if any(c.base_ids or c.domain_ids for c in groups) and corner_spans(design):
        return [{"kind": "cluster", "id": identity} for identity in cluster_ids]
    return None


def indexed_corner_path(design, op):
    """Recognize a retained bundle path by its matching, live Corner wedge."""
    if (
        op.type != "sweep"
        or op.params.bp_positions_nm is None
        or not op.affected_helix_ids
    ):
        return False
    for side in ("incoming", "outgoing"):
        owner, marker, _ = op.id.rpartition(f":{side}-bundle:")
        if marker:
            frame = f"{owner}:{side}-frame:"
            return set(op.affected_helix_ids).issubset(
                h.id
                for h in design.helices
                if (h.lattice_frame_id or "").startswith(frame)
            )
    return False


def absorbed_inputs(design, op):
    """Only preceding features actually recorded before the owning Corner."""
    from backend.core.part_history_proof import command_rows

    if not indexed_corner_path(design, op):
        return set()
    inputs = set()
    for _, kind, params in command_rows(design, None):
        if kind == "deformation" and params.get("id") in op.params.preceding_op_ids:
            inputs.add(("deformation", params["id"]))
        if kind == "corner" and op.id.startswith(params["operation_id"] + ":"):
            return inputs
    return set()
