"""Native overhang repetition: skip unavailable sites, never create free tails."""
from dataclasses import dataclass, field
import uuid

import numpy as np

from backend.core.cluster_copy import ClusterCopyReport
from backend.core.models import StrandType, LatticeType, Direction
from backend.core.constants import HC_CROSSOVER_PERIOD, SQ_CROSSOVER_PERIOD, BDNA_RISE_PER_BP


@dataclass
class OverhangPatternReport(ClusterCopyReport):
    created_overhang_ids: list[str] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    new_helix_origins: dict[str, str] = field(default_factory=dict)


def copy_overhangs(design, ids, offsets, seed, *, next_helical_period=False, axis=None):
    from backend.core.design_geometry import fitting_geometry
    from backend.core.lattice import make_overhang_extrude, overhang_candidate_error, _helix_nucleotide_z_band
    from backend.core.crossover_positions import crossover_neighbor
    from backend.core.routing_identity import identity_scope
    from backend.core.sequences import domain_bp_range

    if (len(design.lattice_frames) > 1 or any(f.plane != 'XY' for f in design.lattice_frames)
            or design.deformations or design.nucleotide_transforms or any(
            c.domain_ids or not np.allclose(c.translation, 0) or not np.allclose(c.rotation, [0, 0, 0, 1]) for c in design.cluster_transforms)):
        raise ValueError("Overhang patterns currently require unposed lattice attachment sites")
    # Period search needs only terminal sites and occupied lattice intervals.
    # Do not materialize every nucleotide merely to locate these sites.
    points = {} if next_helical_period else {
        (n['helix_id'], n['bp_index'], n['direction']): np.asarray(n['backbone_position'])
        for n in fitting_geometry(design)}
    domains_by_helix = {}
    for strand in design.strands:
        for domain in strand.domains:
            domains_by_helix.setdefault(domain.helix_id, []).append(domain)
    occupied = {}
    for h in design.helices:
        if h.grid_pos is None:
            continue
        domains = domains_by_helix.get(h.id, [])
        def bp_z(bp):
            return h.axis_start.z + (h.axis_end.z-h.axis_start.z) * (bp-h.bp_start) / h.length_bp
        bands = [sorted((bp_z(d.start_bp), bp_z(d.end_bp))) for d in domains] if domains and h.length_bp else [_helix_nucleotide_z_band(h)]
        occupied.setdefault(h.grid_pos, []).extend(bands)
    sources = []
    for oid in ids:
        o = next((o for o in design.overhangs if o.id == oid), None)
        if o is None:
            raise ValueError("Source overhang no longer exists")
        s = design.find_strand(o.strand_id)
        indices = [i for i, d in enumerate(s.domains) if d.overhang_id == oid] if s else []
        if len(indices) != 1 or len(s.domains) < 2 or indices[0] not in (0, len(s.domains)-1):
            raise ValueError("Pattern a terminal native overhang with an embedded attachment")
        if o.parent_overhang_id or o.auxiliary_endpoint or o.unpaired_source_helix_id:
            raise ValueError("Chained, auxiliary and separation-created overhangs are not supported by this pattern stage")
        if not np.allclose(o.rotation, [0, 0, 0, 1]) or not np.allclose(o.translation, 0):
            raise ValueError("Pattern an unrotated, untranslated overhang")
        five = indices[0] == 0
        d = s.domains[indices[0]]
        anchor = s.domains[1 if five else -2]
        bp = anchor.start_bp if five else anchor.end_bp
        parent, tip = design.find_helix(anchor.helix_id), design.find_helix(d.helix_id)
        if not parent.grid_pos or not tip.grid_pos or anchor.overhang_id:
            raise ValueError("Overhang patterns require a lattice-rooted extrusion")
        if (not np.isclose(parent.axis_start.x, parent.axis_end.x)
                or not np.isclose(parent.axis_start.y, parent.axis_end.y)):
            raise ValueError("Overhang patterns currently require XY-plane attachment helices")
        vector = tuple(b-a for a, b in zip(parent.grid_pos, tip.grid_pos))
        root = points.get((anchor.helix_id, bp, anchor.direction))
        if root is None and not next_helical_period:
            raise ValueError("Source overhang attachment geometry is missing")
        axis_vector = np.array([parent.axis_end.x-parent.axis_start.x,
                                parent.axis_end.y-parent.axis_start.y,
                                parent.axis_end.z-parent.axis_start.z])
        axis_vector /= np.linalg.norm(axis_vector)
        sign = 1
        if next_helical_period:
            alignment = float(np.dot(axis_vector, axis))
            if abs(alignment) < 1 - 1e-6:
                raise ValueError("Next helical period requires a direction along every attachment helix axis")
            sign = 1 if alignment > 0 else -1
        sources.append((o, five, anchor.direction, len(list(domain_bp_range(d))), root, vector,
                        parent.id, bp, sign))
    result = design.model_copy(deep=True)
    report = OverhangPatternReport()
    period = SQ_CROSSOVER_PERIOD if design.lattice_type == LatticeType.SQUARE else HC_CROSSOVER_PERIOD
    cursors = {o.id: bp for o, _, _, _, _, _, _, bp, _ in sources}
    for key, offset in offsets[1:]:
        for original, five, direction, length, root, vector, parent_id, source_bp, sign in sources:
            candidates = []
            for s in result.strands:
                if s.strand_type != StrandType.STAPLE or not s.domains or s.is_reference:
                    continue
                d = s.domains[0 if five else -1]
                bp = d.start_bp if five else d.end_bp
                h = result.find_helix(d.helix_id)
                point = points.get((d.helix_id, bp, d.direction))
                if (d.overhang_id or d.direction != direction or (point is None and not next_helical_period) or h.grid_pos is None
                        or not np.isclose(h.axis_start.x, h.axis_end.x)
                        or not np.isclose(h.axis_start.y, h.axis_end.y)):
                    continue
                if next_helical_period:
                    if (h.id != parent_id or (bp-source_bp) % period
                            or sign*(bp-cursors[original.id]) <= 0):
                        continue
                elif np.linalg.norm(point - root - offset) > 0.05:
                    continue
                cell = crossover_neighbor(result.lattice_type, *h.grid_pos, bp, is_scaffold=False)
                if cell != tuple(a+b for a, b in zip(h.grid_pos, vector)):
                    continue
                rise = BDNA_RISE_PER_BP if h.axis_end.z >= h.axis_start.z else -BDNA_RISE_PER_BP
                z = h.axis_start.z + (bp-h.bp_start)*rise
                strand_sign = 1 if direction == Direction.FORWARD else -1
                end = z + (length-1)*rise*strand_sign*(1 if five else -1)
                low, high = sorted((z, end))
                if any(low <= b + .2 and high >= a - .2 for a, b in occupied.get(cell, [])):
                    continue
                if next_helical_period or not overhang_candidate_error(result, h, bp, direction, *cell):
                    candidates.append((h.id, bp, cell, low, high))
            if next_helical_period and candidates:
                candidates.sort(key=lambda c: sign*(c[1]-cursors[original.id]))
                nearest = candidates[0][1]
                candidates = [c for c in candidates if c[1] == nearest]
            if len(candidates) != 1:
                report.skipped.append({'instance': key, 'overhang_id': original.id,
                                       'reason': ('No further unique valid helical-period attachment' if next_helical_period
                                                  else 'No unique vacant, phase-matched staple-end attachment')})
                continue
            hid, bp, cell, low, high = candidates[0]
            occupied.setdefault(cell, []).append((low, high))
            cursors[original.id] = bp
            before = {o.id for o in result.overhangs}
            previous_helices = {h.id for h in result.helices}
            with identity_scope(str(uuid.uuid5(uuid.NAMESPACE_URL, f'{seed}/{key}/{original.id}'))):
                result = make_overhang_extrude(result, hid, bp, direction, five, *cell, length)
            new = next(o for o in result.overhangs if o.id not in before)
            parent = result.find_helix(hid)
            for h in result.helices:
                if h.id not in previous_helices:
                    h.lattice_frame_id = parent.lattice_frame_id
                    report.new_helix_origins[h.id] = hid
            new.sequence, new.label = original.sequence, original.label
            new.sub_domains = [sub.model_copy(deep=True, update={
                'id': str(uuid.uuid5(uuid.NAMESPACE_URL, f'{seed}/{key}/{original.id}/{sub.id}'))}) for sub in original.sub_domains]
            target_strand = result.find_strand(new.strand_id)
            if target_strand.sequence is not None:
                from backend.core.sequences import _assemble_overhang_5to3
                sequence = ''.join(_assemble_overhang_5to3(new, length))
                target_strand.sequence = (sequence + target_strand.sequence[length:] if five
                                          else target_strand.sequence[:-length] + sequence)
            report.created_overhang_ids.append(new.id)
    if len(offsets) > 1 and not report.created_overhang_ids:
        raise ValueError("No valid overhang positions at the requested pattern spacing and direction")
    old = {h.id for h in design.helices}
    report.copied_helix_ids = [h.id for h in result.helices if h.id not in old]
    return result, report.copied_helix_ids, [report]
