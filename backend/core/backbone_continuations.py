"""Authored backbone connections between successive records of one helix track.

Sweep stores its new segment as a separate helix in a separate lattice frame.
The strand domain sequence still records an ordinary phosphodiester connection
at the attachment. These edges are not crossovers or newly forced ligations.
Recognition uses authored topology and segment attachment metadata, never geometry.
"""

from __future__ import annotations

from typing import TypeAlias


BackboneSlot: TypeAlias = tuple[str, int, str]
BackboneEdge: TypeAlias = tuple[BackboneSlot, BackboneSlot]


def _slot(helix_id, bp, direction) -> BackboneSlot:
    return helix_id, bp, getattr(direction, "value", direction)


def fitted_miter_join(helices, src, dst):
    """A trimmed segment may repeat or skip a global bp at its fitted port."""
    a, b = helices.get(src.helix_id), helices.get(dst.helix_id)
    if not (a and b and a.phase_miter and b.phase_miter):
        return False
    return any(_matched_ports(a, b, src, dst, left, right)
               for left in a.miter_lanes for right in b.miter_lanes)


def _matched_ports(a, b, src, dst, left, right):
    ports = left.scaffold_join if a.direction == src.direction else left.staple_join
    if left.paired or right.paired:
        return bool(left.paired and right.paired and left.paired.pair == right.paired.pair
                    and left.moving != right.moving and left.transfer == right.transfer
                    and (a.direction == src.direction) == (b.direction == dst.direction)
                    and (left.paired.step == 1) == (src.direction.value == "FORWARD")
                    and (right.paired.step == 1) != (dst.direction.value == "FORWARD")
                    and ports == (src.end_bp, dst.start_bp)
                    and ports == (right.scaffold_join if b.direction == dst.direction else right.staple_join))
    return (a.grid_pos == b.grid_pos and src.direction == dst.direction and a.direction == b.direction
            and ports == (src.end_bp, dst.start_bp)
            and left.moving != right.moving and left.moving == (src.direction.value == "REVERSE")
            and left.model_copy(update={"moving": right.moving, "fit": right.fit}) == right)


def backbone_continuation_edges(design) -> set[BackboneEdge]:
    """Return realized, directed 3′→5′ connections along continuous helix tracks.

    A connection must already appear between adjacent non-reference strand
    domains, on the same lattice cell and polarity at consecutive bp indices
    or at the explicitly recorded ports of a trimmed miter.
    A sweep attachment supplies segment provenance. An explicit forced ligation
    also supplies provenance, allowing independently authored segments to join.
    Existing ligation records are never altered, including periodic metadata.
    Inserted bases are not ordinary backbone continuations and remain distinct.

    Both scaffold and staple edges are included. Merely touching coordinates,
    sharing grid cells, or having adjacent extents does not create an edge.
    """
    helices = {h.id: h for h in design.helices}
    forced = {
        (_slot(fl.three_prime_helix_id, fl.three_prime_bp, fl.three_prime_direction),
         _slot(fl.five_prime_helix_id, fl.five_prime_bp, fl.five_prime_direction)): fl
        for fl in design.forced_ligations
    }
    attachments: dict[str, list[tuple[int, int, set[str]]]] = {}
    for op in design.deformations:
        if op.type != "sweep" or op.params.start_step != 1:
            continue
        direction = op.params.direction
        boundary = op.plane_a_bp if direction == 1 else op.plane_b_bp
        members = set(op.affected_helix_ids or ())
        for hid in members:
            attachments.setdefault(hid, []).append((boundary, direction, members))

    restored_sources = None

    def is_attachment(new: BackboneSlot, source: BackboneSlot) -> bool:
        nonlocal restored_sources
        h_new, h_source = helices[new[0]], helices[source[0]]
        if h_new.lattice_frame_id is None or h_new.lattice_frame_id == h_source.lattice_frame_id:
            return False
        if any(
            new[1] == boundary
            and source[1] == boundary - direction
            and source[0] not in members
            for boundary, direction, members in attachments.get(new[0], ())
        ):
            return True
        if ':incoming-frame:' not in h_new.lattice_frame_id:
            return False
        if restored_sources is None:
            from backend.core.corner_sweep_continuations import attachment_sources
            restored_sources = attachment_sources(design)
        parents, end = restored_sources.get(new[0], (set(), 'end'))
        boundary = h_new.bp_start if end == 'end' else h_new.bp_start + h_new.length_bp - 1
        step = 1 if end == 'end' else -1
        return source[0] in parents and new[1] == boundary and source[1] == boundary - step

    from backend.core.revolute_scaffold import periodic_edges
    periodic = set(periodic_edges(design))
    edges = set()
    for strand in design.strands:
        if strand.is_reference:
            continue
        for first, second in zip(strand.domains, strand.domains[1:]):
            if first.overhang_id or first.binds_overhang_id or second.overhang_id or second.binds_overhang_id:
                continue
            a = _slot(first.helix_id, first.end_bp, first.direction)
            b = _slot(second.helix_id, second.start_bp, second.direction)
            if strand.is_scaffold and (a, b) in periodic and (a, b) not in forced:
                edges.add((a, b))
                continue
            if ((a, b) not in forced and fitted_miter_join(helices, first, second)
                    and strand.is_scaffold == (helices[a[0]].direction == first.direction)):
                edges.add((a, b))
                continue
            if a[0] == b[0] or a[2] != b[2] or b[1] != a[1] + (1 if a[2] == "FORWARD" else -1):
                continue
            h_a, h_b = helices.get(a[0]), helices.get(b[0])
            if (h_a is None or h_b is None or h_a.grid_pos is None
                    or h_a.grid_pos != h_b.grid_pos or h_a.direction != h_b.direction):
                continue
            edge = a, b
            fl = forced.get(edge)
            if fl is not None:
                if not fl.extra_bases:
                    edges.add(edge)
            elif is_attachment(a, b) or is_attachment(b, a):
                edges.add(edge)
    return edges
