"""Local staple protection for paired miters and through-interface inserts."""

from backend.core.backbone_continuations import fitted_miter_join
from backend.core.lattice import make_nick
from backend.core.models import Direction, LatticeType, StrandType
from backend.core.topology_integrity import forced_edge, slot


def _edge(a, b):
    return slot(a.helix_id, a.end_bp, a.direction), slot(
        b.helix_id, b.start_bp, b.direction
    )


def _outer_nick(domain, helix, first, tick, tail, budget):
    """Keep the fitted tail and a full duplex tick, ending on a major tick if possible."""
    step = 1 if domain.direction == Direction.FORWARD else -1
    port = domain.end_bp if first else domain.start_bp
    span = abs(domain.end_bp - domain.start_bp) + 1
    marks = {m.bp_index: m.delta for m in helix.loop_skips}
    toward_port = step if first else -step
    offsets = {
        (port - bp) * toward_port: delta
        for bp, delta in marks.items()
        if 0 <= (port - bp) * toward_port < span
    }
    total = span + sum(offsets.values())
    # Distance from the bridge to the first base of the released arm.
    minimum = tick + tail
    fallback = None
    for keep in range(minimum, span - tick + 1):
        nick = port - step * keep if first else port + step * (keep - 1)
        if nick in marks or nick + step in marks:
            continue
        retained = keep + sum(v for pos, v in offsets.items() if pos < keep)
        if retained < minimum:
            continue
        if total - retained < tick:
            break
        if fallback is None:
            fallback = nick
        if retained > budget:
            break
        if max(nick, nick + step) % tick == 0:
            return nick
    return fallback


def prepare_join_bridges(design, excluded, maximum):
    """Free both outer arms, including on a stem→crossbar→stem precursor.

    A short internal crossbar domain can be shared by two residual inserts.
    Keep both cuts together unless a full tick can be freed between them.
    Never infer a Join from proximity,
    or split a staple carrying unrelated edits or a hand-authored ligation.
    """
    axes = {h.id: h for h in design.helices}
    inserts = {
        forced_edge(f): len(f.extra_bases)
        for f in design.forced_ligations
        if f.phase_join_steps
    }
    modified = {ext.strand_id for ext in design.extensions}
    tick = 7 if design.lattice_type == LatticeType.HONEYCOMB else 8

    def join_edges(s):
        for a, b in zip(s.domains, s.domains[1:]):
            edge = _edge(a, b)
            if edge in inserts or (
                any(m.paired for m in axes[a.helix_id].miter_lanes)
                and fitted_miter_join(axes, a, b)
            ):
                yield edge

    def selected(s):
        return (
            s.strand_type == StrandType.STAPLE
            and not s.is_reference
            and s.id not in excluded
        )

    for s in design.strands:
        if (
            not selected(s)
            or s.loops
            or s.id in modified
            or len(s.domains) not in (2, 3)
        ):
            continue
        edges = list(join_edges(s))
        if len(edges) != len(s.domains) - 1:
            continue
        nicks = []
        extra = sum(inserts.get(e, 0) for e in edges)
        if len(edges) == 2:
            middle = s.domains[1]
            axis = axes[middle.helix_id]
            left = _outer_nick(middle, axis, False, tick, 0, 2 * tick)
            right = _outer_nick(middle, axis, True, tick, 0, 2 * tick)
            step = 1 if middle.direction == Direction.FORWARD else -1
            if (
                left is not None
                and right is not None
                and (right - left) * step >= tick
                and not axis.loop_skips
            ):
                nicks.extend(((middle, left), (middle, right)))
                extra = 0  # the inserts are now on separate staples
            else:
                extra += abs(middle.end_bp - middle.start_bp) + 1
        for first, d in ((True, s.domains[0]), (False, s.domains[-1])):
            h = axes[d.helix_id]
            port = d.end_bp if first else d.start_bp
            a, b = edges[0 if first else -1]
            tail = next(
                (
                    abs(port - lane.paired.root_bp)
                    for lane in h.miter_lanes
                    if lane.paired and lane.staple_join == (a[1], b[1])
                ),
                0,
            )
            nick = _outer_nick(d, h, first, tick, tail, ((maximum or 56) - extra) // 2)
            if nick is not None:
                nicks.append((d, nick))
        for d, nick in nicks:
            design = make_nick(
                design,
                d.helix_id,
                nick,
                d.direction,
                predicate=lambda strand: strand.strand_type == StrandType.STAPLE,
            )
    return design, {s.id for s in design.strands if selected(s) and any(join_edges(s))}
