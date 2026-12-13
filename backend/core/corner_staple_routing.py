"""Keep authored corner staple bridges intact while freeing their long duplex arms."""

from backend.core.backbone_continuations import fitted_miter_join
from backend.core.lattice import make_nick
from backend.core.topology_integrity import forced_edge, slot


def prepare_bridges(design, link_ids, excluded, maximum):
    """Nick back from each end of a native two-domain bridge, never at the seam."""
    helices = {h.id: h for h in design.helices}
    forced = {forced_edge(f): len(f.extra_bases or "") for f in design.forced_ligations if f.id in link_ids}
    margin = 14 if design.lattice_type.value == "HONEYCOMB" else 16

    def bridges(doc):
        for s in doc.strands:
            if s.is_reference or s.strand_type.value != "staple" or s.id in excluded:
                continue
            for a, b in zip(s.domains, s.domains[1:]):
                edge = slot(a.helix_id, a.end_bp, a.direction), slot(b.helix_id, b.start_bp, b.direction)
                if edge in forced or fitted_miter_join(helices, a, b):
                    yield s, a, b, forced.get(edge, 0)

    modified = {ext.strand_id for ext in design.extensions}
    for strand, first, second, extra in bridges(design):
        # Preserve hand-edited bridges whole. Only free the arms of plain precursors.
        if len(strand.domains) != 2 or strand.loops or strand.id in modified:
            continue
        budget = (maximum or 56) - extra
        for index, d in enumerate((first, second)):
            step = 1 if d.direction.value == "FORWARD" else -1
            span = abs(d.start_bp - d.end_bp) + 1
            marks = {m.bp_index: m.delta for m in helices[d.helix_id].loop_skips}
            target = min(margin, (budget + index) // 2)
            for keep in range(max(8, target), span - 6):
                nick = d.start_bp + step * (keep - 1) if index else d.end_bp - step * keep
                if nick in marks or nick + step in marks:
                    continue
                free = span - keep + sum(v for bp, v in marks.items()
                                         if ((bp - nick) * step > 0) == bool(index)
                                         and min(d.start_bp, d.end_bp) <= bp <= max(d.start_bp, d.end_bp))
                if free < 7:
                    break
                design = make_nick(design, d.helix_id, nick, d.direction)
                break
    return design, {s.id for s, *_ in bridges(design)}
