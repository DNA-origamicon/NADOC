"""Bind full Revolute geometry to scaffold caps, without routing any staples.

Versioned on the Autoscaffold row so older histories retain their original span.
"""
import math

from backend.core.constants import BDNA_RISE_PER_BP, HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD


def full_revolutes(design):
    return [op for op in design.deformations
            if op.id.startswith('revolute_') and op.type == 'bend'
            and op.params.polymer_circle_count == 1]


def bind_scaffold_caps(before, after, kind):
    operations = full_revolutes(before)
    if not operations:
        return after, []
    if kind not in {'auto-scaffold-seamed', 'auto-scaffold-matched'}:
        raise ValueError('Full Revolute requires seamed Autoscaffold with matched periodic ends')
    period = HC_CROSSOVER_PERIOD if after.lattice_type.value == 'HONEYCOMB' else SQ_CROSSOVER_PERIOD
    from backend.core.scaffold_connections import route_revolute_tracks, scaffold_connections
    required = joined_boundaries(before, scaffold_connections(before)) if route_revolute_tracks() else set()
    if required and not required <= scaffold_connections(after):
        raise ValueError('Joined Revolute routing lost a required periodic backbone step.')
    replacements, adjustments = {}, []
    for op in operations:
        if op.params.curvature_deg_per_bp <= 0:
            raise ValueError('Full Revolute requires positive circular curvature')
        ids = set(op.affected_helix_ids)
        if not ids or not ids <= {h.id for h in after.helices}:
            raise ValueError('Full Revolute scaffold membership is incomplete')
        joined = any(a[0] in ids for a, b in required)
        coverage = {hid: [] for hid in ids}
        for strand in after.scaffolds():
            strand_ids = {d.helix_id for d in strand.domains}
            if strand_ids & ids and strand_ids - ids and not joined:
                raise ValueError('Full Revolute must be a separate scaffold routing group')
            for domain in strand.domains:
                if domain.helix_id in ids:
                    coverage[domain.helix_id].extend((domain.start_bp, domain.end_bp))
        if any(not points for points in coverage.values()):
            raise ValueError('Every full Revolute helix requires scaffold coverage')
        caps = [(min(points), max(points)) for points in coverage.values()]
        spans = {hi - lo + 1 for lo, hi in caps}
        if len(spans) != 1 or next(iter(spans)) % period:
            raise ValueError('Full Revolute needs equal, lattice-periodic scaffold cap spans; matched-end routing was not feasible')
        span = spans.pop()
        if joined:
            if any(cap != (op.plane_a_bp, op.plane_b_bp) for cap in caps):
                raise ValueError('Joined Revolute scaffold would move a fitted boundary.')
            continue
        low, high = min(lo for lo, _ in caps), max(hi for _, hi in caps)
        current = next(item for item in after.deformations if item.id == op.id)
        replacements[op.id] = current.model_copy(update=dict(
            plane_a_bp=low, plane_b_bp=high,
            params=current.params.model_copy(update={'curvature_deg_per_bp': 360 / span})))
        old_radius = BDNA_RISE_PER_BP / math.radians(op.params.curvature_deg_per_bp)
        radius = span * BDNA_RISE_PER_BP / (2 * math.pi)
        adjustments.append(dict(operation_id=op.id, repeat_span_bp=span,
                                previous_radius_nm=old_radius, realized_radius_nm=radius))
    return after.copy_with(deformations=[replacements.get(op.id, op) for op in after.deformations]), adjustments


def periodic_edges(design):
    """Directed same-helix backbone steps across a complete lattice repeat.

    Only the exact boundary of an integral full turn can wrap. In particular,
    ordinary matched-end rings with staggered caps do not acquire these edges.
    """
    period = HC_CROSSOVER_PERIOD if design.lattice_type.value == 'HONEYCOMB' else SQ_CROSSOVER_PERIOD
    helices = {h.id: h for h in design.helices}
    for op in full_revolutes(design):
        lo, hi = op.plane_a_bp, op.plane_b_bp
        length = hi - lo + 1
        if length <= 0 or length % period or not math.isclose(
                length * op.params.curvature_deg_per_bp, 360, abs_tol=1e-8):
            continue
        for hid in op.affected_helix_ids:
            h = helices.get(hid)
            if h is None or h.bp_start != lo or h.length_bp != length:
                continue
            direction = h.direction.value
            a, b = (hi, lo) if direction == 'FORWARD' else (lo, hi)
            yield (hid, a, direction), (hid, b, direction)


def joined_boundaries(design, fixed):
    """Require the full periodic cut for every ring with external connections."""
    wraps = {a[0]: (a, b) for a, b in periodic_edges(design)}
    required = set()
    for op in full_revolutes(design):
        ids = set(op.affected_helix_ids)
        if not any((a[0] in ids) != (b[0] in ids) for a, b in fixed):
            continue
        if not ids <= wraps.keys():
            raise ValueError('Joined Revolute requires a complete lattice-periodic turn at its fitted radius.')
        required.update(wraps[h] for h in ids)
    return required
