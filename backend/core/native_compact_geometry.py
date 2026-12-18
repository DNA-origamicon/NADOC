"""Compact display columns from the existing native array/slab authorities.

The bounded path avoids constructing transient nucleotide dictionaries for
ordinary occupied helical DNA. Chemical residues, extensions, bridges, and
per-nucleotide edits retain the complete record pipeline. This module changes
serialization work, never the definition of a native placement.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from backend.core.design_geometry import native_full_arrays_for_helix, native_full_phase_roll_rad
from backend.core.models import Design, Direction
from backend.core.domain_assignment import assign_domains, native_domains_available
from backend.core.native_full_placement import SOURCE
from backend.core.native_slab_placement import native_slab_poses_for_arrays


def native_compact_geometry(
    design: Design, *, helix_ids: frozenset[str] | None = None, allow_overhangs: bool = False,
    part_view: bool = False, positions_only: bool = False, miter_inputs=None, reuse_arrays=False,
) -> dict | None:
    """Return exact compact columns, or None when the general path is required.

    Array order is inherited from native_full_arrays_for_helix, including loop
    copies and skips. Domain assignment follows the existing last-domain-wins
    rule; unoccupied complementary slots are never emitted. Partial feeds keep
    the full design as placement context, filtering only emitted helices. Native
    overhangs can opt in: their frames still come from the same array authority.
    """
    # Empty periodic joins connect existing cap beads. They introduce no
    # additional coordinates. Inserts still take the complete record path.
    if part_view and (any(not link.is_periodic_seam for link in design.forced_ligations)
                      or design.flexible_connections
                      or design.atomistic_reference or design.nanoparticles
                      or any(s.is_reference for s in design.strands)):
        return None
    if (any(s.loops for s in design.strands) or design.extensions or design.overhang_connections or (design.overhangs and not allow_overhangs)
            or any(link.extra_bases for link in design.forced_ligations)
            or design.flexible_segment_marks
            or design.nucleotide_transforms or design.photoproduct_junctions
            or any(h.native_residues or (h.phase_miter and not part_view) for h in design.helices)):
        return None
    helices = {h.id: h for h in design.helices}
    if len(helices) != len(design.helices):
        return None
    domains = defaultdict(list)
    for strand in design.strands:
        if not strand.domains:
            continue
        first, last = strand.domains[0], strand.domains[-1]
        five = (first.helix_id, first.start_bp, first.direction)
        three = (last.helix_id, last.end_bp, last.direction)
        if strand.circular:
            five = three = (None, 0, None)
        for index, domain in enumerate(strand.domains):
            if helix_ids is not None and domain.helix_id not in helix_ids:
                continue
            helix = helices.get(domain.helix_id)
            lo, hi = sorted((domain.start_bp, domain.end_bp))
            if helix is None or lo < helix.bp_start or hi >= helix.bp_start + helix.length_bp:
                return None
            domains[helix.id].append((strand, index, domain, lo, hi, five, three))

    from backend.core.display_array_cache import cache, placement_keys
    placement_key = placement_keys(design) if reuse_arrays else None
    compact = {}
    for helix in design.helices:
        if (helix_ids is not None and helix.id not in helix_ids) or helix.id.startswith("__lnk__"):
            continue
        key = placement_key(helix) if placement_key else None
        arrays = (cache.get(key, lambda: native_full_arrays_for_helix(helix, design))
                  if key else native_full_arrays_for_helix(helix, design))
        if arrays.get("placement_source") != SOURCE:
            return None
        bps, directions = arrays["bp_indices"], arrays["directions"]
        count = len(bps)
        occupied = np.zeros(count, dtype=bool)
        opposite_occupied = np.zeros(count, dtype=bool)
        sid, stype, ohid = (np.full(count, None, dtype=object) for _ in range(3))
        did = np.zeros(count, dtype=np.int32)
        is5, is3 = (np.zeros(count, dtype=bool) for _ in range(2))
        if native_domains_available() and domains[helix.id]:
            rows = domains[helix.id]
            owner, opposite_occupied = assign_domains(bps, directions,
                [(lo, hi, int(domain.direction == Direction.REVERSE))
                 for _, _, domain, lo, hi, _, _ in rows])
            occupied = owner >= 0
            indices = owner[occupied]
            sid[occupied] = np.asarray([r[0].id for r in rows], dtype=object)[indices]
            stype[occupied] = np.asarray([r[0].strand_type.value for r in rows], dtype=object)[indices]
            ohid[occupied] = np.asarray([r[2].overhang_id for r in rows], dtype=object)[indices]
            did[occupied] = np.asarray([r[1] for r in rows], dtype=np.int32)[indices]
            for target, endpoint in ((is5, 5), (is3, 6)):
                endpoint_bp = np.asarray([r[endpoint][1] for r in rows], dtype=np.int64)
                endpoint_here = np.asarray([(helix.id, r[2].direction) == (r[endpoint][0], r[endpoint][2]) for r in rows])
                target[occupied] = (bps[occupied] == endpoint_bp[indices]) & endpoint_here[indices]
        else:
            for strand, index, domain, lo, hi, five, three in domains[helix.id]:
                direction = int(domain.direction == Direction.REVERSE)
                mask = (directions == direction) & (bps >= lo) & (bps <= hi)
                occupied[mask] = True
                opposite_occupied |= (directions != direction) & (bps >= lo) & (bps <= hi)
                sid[mask], stype[mask], ohid[mask] = strand.id, strand.strand_type.value, domain.overhang_id
                did[mask] = index
                is5[mask] = ((bps[mask] == five[1]) if (helix.id, domain.direction) == (five[0], five[2]) else False)
                is3[mask] = ((bps[mask] == three[1]) if (helix.id, domain.direction) == (three[0], three[2]) else False)
        if not np.any(occupied):
            continue
        # Keep original interleaved row order when evaluating the shared slab
        # authority, exactly as the record pipeline does before compact packing.
        selected = {key: value[occupied] if isinstance(value, np.ndarray) and len(value) == count else value
                    for key, value in arrays.items()}
        if key:
            # The slab batch depends on the exact interleaved site inventory,
            # including repeated bases. Ownership and color are irrelevant.
            def slabs():
                centers, rotations = native_slab_poses_for_arrays(selected)
                return dict(centers=centers, rotations=rotations)
            batch = cache.get((key, np.packbits(occupied).tobytes()), slabs)
            centers, quaternions = batch["centers"], batch["rotations"]
        else:
            centers, quaternions = native_slab_poses_for_arrays(selected)
        selected_directions = directions[occupied]
        _, first_indices = np.unique(selected_directions, return_index=True)
        buckets = {}
        for direction in selected_directions[np.sort(first_indices)]:
            mask = occupied & (directions == direction)
            slab_mask = selected_directions == direction
            buckets[("FORWARD", "REVERSE")[int(direction)]] = {
                "bp": bps[mask], "bb": arrays["positions"][mask],
                "bs": arrays["base_positions"][mask], "bn": arrays["base_normals"][mask],
                "at": arrays["axis_tangents"][mask], "sp": centers[slab_mask],
                "sq": quaternions[slab_mask], "pv": [SOURCE] * int(mask.sum()),
                "sid": sid[mask].tolist(), "stype": stype[mask].tolist(),
                "is5": is5[mask], "is3": is3[mask], "did": did[mask], "ohid": ohid[mask].tolist(),
                "unpaired": ~opposite_occupied[mask],
            }
            if part_view:
                bucket = buckets[("FORWARD", "REVERSE")[int(direction)]]
                if positions_only:
                    for name in ("stype", "is5", "is3", "did", "ohid", "unpaired"):
                        del bucket[name]
                    n = len(bucket["bp"])
                    bucket.update(extid=[None]*n, ismod=[False]*n, mod=[None]*n)
                else:
                    az = arrays["azimuths"]
                    bucket.update(ap=arrays["axis_points"][mask], rh=arrays["radial_hats"][mask],
                                  az=az[mask], go=(az[1::2]-az[::2])[np.flatnonzero(mask)//2],
                                  roll=native_full_phase_roll_rad(design))
        compact[arrays["helix_id"]] = buckets
    if part_view:
        _project_miters(design, compact, miter_inputs)
    return compact


def geometry_arrays_to_lists(value):
    """Keep the compatibility JSON response ordinary arrays at its boundary."""
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, dict):
        return {key: geometry_arrays_to_lists(item) for key, item in value.items()}
    # Native columns are direct dictionary leaves. Existing JSON metadata,
    # axes, and Design lists need no traversal or duplicate allocations.
    return value

def _project_miters(design, compact, miter_inputs):
    """Only miter tails require individual records. Use Full's projector verbatim."""
    from backend.core.phase_miter import project_full, tail_sites

    sites, sequence = miter_inputs if miter_inputs is not None else (tail_sites(design), None)
    targets, records = [], []
    for hid, bp, direction in sites:
        bucket = compact.get(hid, {}).get(direction)
        if bucket is None:
            continue
        # Only copy zero receives the fitted port, as in project_full.
        i = np.searchsorted(bucket["bp"], bp, side="left")
        if i == len(bucket["bp"]) or bucket["bp"][i] != bp:
            continue
        targets.append((bucket, i))
        records.append(dict(helix_id=hid, bp_index=bp, direction=direction))
    project_full(design, records, sites=sites, sequence=sequence)
    fields = dict(bb="backbone_position", bs="base_position", bn="base_normal",
                  at="axis_tangent", sp="slab_position", sq="slab_quaternion",
                  pv="placement_source")
    for (bucket, i), record in zip(targets, records):
        for column, name in fields.items():
            bucket[column][i] = record[name]
