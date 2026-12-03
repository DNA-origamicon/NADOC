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
    replacements, adjustments = {}, []
    for op in operations:
        if op.params.curvature_deg_per_bp <= 0:
            raise ValueError('Full Revolute requires positive circular curvature')
        ids = set(op.affected_helix_ids)
        if not ids or not ids <= {h.id for h in after.helices}:
            raise ValueError('Full Revolute scaffold membership is incomplete')
        coverage = {hid: [] for hid in ids}
        for strand in after.scaffolds():
            strand_ids = {d.helix_id for d in strand.domains}
            if strand_ids & ids and strand_ids - ids:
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
