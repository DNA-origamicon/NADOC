"""Revolute diagnostics and replay-only support for the former combined tool.

New authoring uses separate scaffold/staple/loop operations. The version-one
combined builder remains here only to reproduce previously recorded histories.
No placement kernel or strand traversal convention is defined here.
"""
import math
import uuid

import numpy as np

from backend.core.constants import BDNA_RISE_PER_BP as RISE, HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD
from backend.core.models import Design

ALGORITHM = 'existing-periodic-v1'
LOOP_ALGORITHM = 'signed-square-twist-v2'
MAX_ROUTING_CELLS = 20_000


def nearest_repeat_length(source, body, nominal_length, extrude):
    """Bounded search using real matched caps, not a predicted padding formula."""
    from backend.api.part_auto_commands import scaffold
    period = HC_CROSSOVER_PERIOD if source.lattice_type.value == 'HONEYCOMB' else SQ_CROSSOVER_PERIOD
    candidates = []
    for length in (nominal_length - 2 * period, nominal_length - period, nominal_length):
        if length < 2:
            continue
        created, _ = extrude(length)
        old = {h.id for h in source.helices}
        ids = {h.id for h in created.helices if h.id not in old}
        d = Design(lattice_type=created.lattice_type,
                   helices=[h for h in created.helices if h.id in ids],
                   strands=[s for s in created.strands if all(x.helix_id in ids for x in s.domains)],
                   lattice_frames=created.lattice_frames)
        try:
            d, _ = scaffold('auto-scaffold-matched', d, history_seed=str(body.history_seed))
            d, _ = scaffold('route-for-polymerization', d, history_seed=str(body.history_seed))
            span, _, _ = repeat_span(d)
        except ValueError:
            continue
        radius = span * RISE / (2 * math.pi)
        candidates.append((abs(radius - body.radius_nm), length))
    return min(candidates)[1] if candidates else nominal_length


def scoped_new_bundle(source, created, operation):
    """Only freshly authored helices can enter this routing pipeline."""
    old = {h.id for h in source.helices}
    helices = [h.model_copy(update={'label': h.label if h.label is not None else str(index)})
               for index, h in enumerate(created.helices) if h.id not in old]
    ids = {h.id for h in helices}
    # Existing frames belong to the source clusters, outside this routing scope.
    frame_ids = {h.lattice_frame_id for h in helices}
    frames = [f for f in created.lattice_frames if f.id in frame_ids]
    placements = {f.placement_cluster_id for f in frames}
    return Design(lattice_type=created.lattice_type, helices=helices,
                  strands=[s for s in created.strands if all(d.helix_id in ids for d in s.domains)],
                  lattice_frames=frames, deformations=[operation],
                  cluster_transforms=[c for c in created.cluster_transforms if c.id in placements])


def contour_report(design, radius, degrees):
    """Integer contour targets, and actual compensation, in the Bend frame."""
    from backend.core.loop_skip_calculator import (
        _bundle_centroid_and_tangent, _helix_cross_section_offset,
        _active_intervals_for_helices, forbidden_loop_skip_bps,
    )
    op = design.deformations[0]
    centroid, tangent = _bundle_centroid_and_tangent(design.helices)
    phi = math.radians(op.params.direction_deg)
    bend = np.array([math.cos(phi), math.sin(phi), 0.])
    bend -= np.dot(bend, tangent) * tangent
    if np.linalg.norm(bend) < 1e-10:
        raise ValueError('Revolute bend direction is parallel to its helix axes')
    bend /= np.linalg.norm(bend)
    forbidden = forbidden_loop_skip_bps(design)
    rows = []
    for index, helix in enumerate(design.helices):
        outward = -float(np.dot(_helix_cross_section_offset(helix, centroid, tangent), bend))
        # Open arcs include both endpoint sites and retain the router's cap
        # stagger. Each helix's contour spans its actual overlap with Bend.
        angle = degrees
        endpoint = int(degrees < 360)
        if endpoint:
            span = max(0, min(op.plane_b_bp, helix.bp_start + helix.length_bp - 1)
                       - max(op.plane_a_bp, helix.bp_start))
            angle = span * op.params.curvature_deg_per_bp
        target = math.radians(angle) * (radius + outward) / RISE
        nominal = math.radians(angle) * radius / RISE
        required = round(target) - round(nominal)
        actual = sum(mark.delta for mark in helix.loop_skips)
        intervals = _active_intervals_for_helices(design, {helix.id})
        available = sum(1 for lo, hi in intervals for bp in range(lo, hi)
                        if bp not in forbidden.get(helix.id, set()))
        unsafe = sum(1 for mark in helix.loop_skips
                     if mark.bp_index in forbidden.get(helix.id, set())
                     or not any(lo <= mark.bp_index < hi for lo, hi in intervals))
        rows.append(dict(helix_label=helix.label if helix.label is not None else index,
                         radius_nm=radius + outward, angle_deg=angle,
                         target_bp=round(target) + endpoint,
                         required_delta_bp=required, applied_delta_bp=actual,
                         residual_bp=required - actual, available_sites=available,
                         unsafe_marks=unsafe,
                         fractional_strain=outward / radius,
                         recommended_density=abs(outward / radius) <= 1 / 7,
                         within_legacy_density_limit=abs(outward / radius) <= 3 / 7))
    return rows


def repeat_span(design):
    """Require one shared translation across all actual seam cap identities."""
    seams = [s for s in design.forced_ligations if s.is_periodic_seam]
    if not seams:
        raise ValueError('Periodic routing produced no seam strands')
    if any(s.three_prime_helix_id != s.five_prime_helix_id for s in seams):
        raise ValueError('Revolute requires same-helix periodic seam endpoints')
    spans = {abs(s.three_prime_bp - s.five_prime_bp) + 1 for s in seams}
    if len(spans) != 1:
        raise ValueError('Periodic seam spans disagree; a common revolution cannot close all seams')
    return spans.pop(), min(min(s.three_prime_bp, s.five_prime_bp) for s in seams), max(
        max(s.three_prime_bp, s.five_prime_bp) for s in seams)


def seam_frame_measurement(near, far_next):
    """Separate tangent mismatch from axial phase by minimal parallel transport."""
    a, b = far_next[:3, 2], near[:3, 2]
    cross = np.cross(a, b)
    cosine = float(np.clip(np.dot(a, b), -1, 1))
    if cosine < -1 + 1e-8:
        phase = None  # antiparallel transport is ambiguous
    else:
        skew = np.array([[0, -cross[2], cross[1]], [cross[2], 0, -cross[0]],
                         [-cross[1], cross[0], 0]])
        transported = (np.eye(3) + skew + skew @ skew / (1 + cosine)) @ far_next[:3, 0]
        phase = math.degrees(math.atan2(float(np.dot(b, np.cross(near[:3, 0], transported))),
                                       float(np.dot(near[:3, 0], transported))))
    return dict(next_frame_distance_nm=float(np.linalg.norm(near[:3, 3] - far_next[:3, 3])),
                tangent_gap_deg=math.degrees(math.acos(cosine)), phase_error_deg=phase)


def route_bundle(design, body):
    """Compose existing public command builders; deterministic seed per stage."""
    from backend.api.part_auto_commands import scaffold, crossovers
    from backend.api.part_loop_commands import build as realize
    from backend.core.lattice import nick_all_major_ticks, grow_staples
    from fastapi import HTTPException

    if body.strand_filter != 'both':
        raise ValueError('Integrated routing requires Both scaffold and staple strands')
    if sum(h.length_bp for h in design.helices) > MAX_ROUTING_CELLS:
        raise ValueError(f'Integrated routing is limited to {MAX_ROUTING_CELLS} base-pair cells')
    seed = lambda stage: str(uuid.uuid5(body.history_seed, stage))
    full = body.degrees == 360
    steps = []
    kind = 'auto-scaffold-matched' if full else 'auto-scaffold-seamed'
    design, result = scaffold(kind, design, history_seed=seed(kind))
    from backend.core.scaffold_invariants import scaffold_routing_invariants
    clearance_errors = scaffold_routing_invariants(design)
    if clearance_errors:
        raise ValueError('; '.join(clearance_errors))
    steps.append(dict(tool=kind, history_seed=seed(kind)))
    warnings = list(result.warnings)
    # Complete the interior staples before adding dedicated periodic strands.
    # Ordinary staple nick/merge operations must never rewrite those seams.
    from backend.core.routing_identity import identity_scope
    with identity_scope(seed('staples')):
        # Same topology ordering as Full Autostaple: growing before crossover
        # placement would recreate long precursors and sacrifice its nick grid.
        design = nick_all_major_ticks(design, avoid_single_base_staples=True)
        design, _ = crossovers(design, history_seed=seed('crossovers'))
        design = grow_staples(design, max_merged_length=56)
    steps.extend([dict(stage='Nick staple precursors at major ticks', history_seed=seed('staples')),
                  dict(tool='auto-crossover', history_seed=seed('crossovers')),
                  dict(stage='Grow staple fragments', max_length=56, history_seed=seed('staples'))])
    if full:
        design, result = scaffold('route-for-polymerization', design, history_seed=seed('polymer'))
        steps.append(dict(tool='route-for-polymerization', history_seed=seed('polymer')))
        # This composite has already run Autoscaffold. The standalone helper
        # cannot see the outer command's not-yet-recorded feature row.
        warnings.extend(w for w in result.warnings if 'autoscaffold' not in w.lower())
        span, low, high = repeat_span(design)
    else:
        low = min(h.bp_start for h in design.helices)
        high = max(h.bp_start + h.length_bp - 1 for h in design.helices)
        span = high - low
    op = design.deformations[0]
    op = op.model_copy(update=dict(plane_a_bp=low, plane_b_bp=high,
        params=op.params.model_copy(update=dict(curvature_deg_per_bp=body.degrees / span))))
    design = design.copy_with(deformations=[op])
    radius = span * RISE / math.radians(body.degrees)
    steps.append(dict(tool='bend', plane_a_bp=low, plane_b_bp=high,
                      curvature_deg_per_bp=body.degrees / span))
    try:
        design = realize(design, algorithm=LOOP_ALGORITHM)
    except HTTPException as exc:
        raise ValueError(str(exc.detail)) from exc
    steps.append(dict(tool='apply-loop-skips', algorithm=LOOP_ALGORITHM))
    return design, dict(realized_radius_nm=radius, repeat_span_bp=span,
                        construction=steps, warnings=warnings)


def routing_report(design, radius, degrees, *, routed=False):
    """Read-only measurements, never a folding or molecular-closure certificate."""
    rows = contour_report(design, radius, degrees)
    errors, warnings = [], []
    if any(r['radius_nm'] <= 0 for r in rows):
        errors.append('The cross-section reaches or crosses the revolution axis')
    if any(not r['within_legacy_density_limit'] for r in rows):
        errors.append('Required contour compensation exceeds the existing bend placement limit')
    if any(not r['recommended_density'] for r in rows):
        warnings.append('Some helices exceed the recommended bend compensation density')
    report = dict(helices=rows, errors=errors, warnings=warnings, routed=routed,
                  status='blocked' if errors else 'not_routed', seam_measurements=[],
                  crossover_gaps=[], bond_review=None)
    if not routed:
        return report
    for row in rows:
        if row['unsafe_marks']:
            errors.append(f"Helix {row['helix_label']} has compensation at a protected or unpaired site")
        if abs(row['required_delta_bp']) > row['available_sites']:
            errors.append(f"Helix {row['helix_label']} lacks enough safe compensation sites")
    from backend.core.design_bond_review import review_design_bonds
    from backend.core.validator import validate_design
    from backend.core.periodic_polymer import _iter_seam_frames
    # End clearance was checked before polymerization deliberately filled the
    # bare caps with complementary connectors. Rechecking afterward would
    # incorrectly classify those intended connector strands as an obstruction.
    if len(design.scaffolds()) != 1:
        errors.append('Routing did not produce one scaffold path')
    validation = validate_design(design)
    for verdict in validation.results:
        if not verdict.ok:
            message = verdict.message
            labels = {h.id: h.label if h.label is not None else str(i) for i, h in enumerate(design.helices)}
            for hid in sorted(labels, key=lambda hid: -len(hid)):
                message = message.replace(hid, f'Helix {labels[hid]}')
            errors.append(message)
    residual = max((abs(r['residual_bp']) for r in rows), default=0)
    if residual > 1:
        warnings.append(f'Existing compensation leaves up to {residual} bp contour mismatch')
    if design.lattice_type.value == 'SQUARE':
        warnings.append('Contour residual includes the existing square-lattice twist correction')
    seams = [s for s in design.forced_ligations if s.is_periodic_seam]
    if degrees == 360:
        frames = _iter_seam_frames(design)
        if len(frames) != len(seams) or len(seams) != len(design.helices):
            errors.append('Periodic endpoint geometry is incomplete')
        for index, (near, far_next) in enumerate(frames):
            label = design.find_helix(seams[index].three_prime_helix_id).label if len(frames) == len(seams) else None
            report['seam_measurements'].append(dict(helix_label=label, **seam_frame_measurement(near, far_next)))
        warnings.append('Seam frame residuals are measurements; molecular closure is not certified')
    # Traverse realized domain transitions, not merely stored crossover records.
    sites = {h.id: set() for h in design.helices}
    for strand in design.active_strands():
        for a, b in zip(strand.domains, strand.domains[1:]):
            if a.helix_id != b.helix_id:
                sites[a.helix_id].add(a.end_bp)
                sites[b.helix_id].add(b.start_bp)
    span = math.radians(degrees) * radius / RISE
    for h, row in zip(design.helices, rows):
        points = sorted(sites[h.id])
        gaps = [b-a for a, b in zip(points, points[1:])]
        if degrees == 360 and points:
            gaps.append(max(0, span - (points[-1] - points[0])))
        elif points:
            gaps.extend([points[0]-h.bp_start, h.bp_start+h.length_bp-1-points[-1]])
        gap = max(gaps, default=span)
        report['crossover_gaps'].append(dict(helix_label=row['helix_label'],
            count=len(points), max_gap_bp=gap, max_gap_degrees=gap / span * degrees))
        if not points:
            errors.append(f"Helix {row['helix_label']} has no interhelix connection")
    report['bond_review'] = review_design_bonds(design)
    if report['bond_review']['review_required']:
        warnings.append('Backbone geometry requires review; inspect the bond report')
    report['status'] = 'blocked' if errors else 'review_required' if warnings else 'routed'
    return report
