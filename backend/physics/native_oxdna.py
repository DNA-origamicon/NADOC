"""Explicit native chemical-landmark → calibrated oxDNA particle-frame boundary.

Native Full O5′ sites are not oxDNA centres of mass. The particle projection uses
the same transported helical site, with the existing physical phase convention;
it never estimates an axis from endpoints, infers provenance from a radius, or
changes native geometry. Authored untagged physical inputs remain physical.
"""

from __future__ import annotations

import math

import numpy as np

from backend.core.constants import BASE_DISPLACEMENT, HELIX_RADIUS
from backend.core.native_full_placement import SOURCE, NativePlacementError, positions_in_native_frame

PHYSICAL_SOURCE = "oxdna-particle-frame-v1"


class UnsupportedOxdnaPlacementError(NativePlacementError):
    """An authored landmark has no calibrated particle-frame conversion."""


def _physical_record(record):
    return {key: value for key, value in record.items()
            if key != "helical_site" and not key.startswith("slab_")}


def _miter_atoms(design):
    """Replay the fitted join atoms in the same posed frame as Full."""
    from backend.core.atomistic import _build_sequence_map, _native_local_defs
    from backend.core.phase_miter import tail_sites, world_sites, BASES

    sites = tail_sites(design) if getattr(design, "helices", None) else {}
    if not sites:
        return {}
    sequence = _build_sequence_map(design)
    atoms = {}
    for key, xyz in world_sites(design, sites, sequence).items():
        base = sequence.get(key, "T").upper()
        definitions = _native_local_defs("D" + (base if base in BASES else "T"), key[2])
        atoms[key] = (xyz, definitions)
    return atoms


def _miter_particle(record, site, identity):
    from backend.core.phase_miter import full_landmarks
    from backend.core.constants import OXDNA_LENGTH_UNIT
    from backend.core.nucleotide_landmarks import PURINE_RING, PYRIMIDINE_RING

    # Full projects O5′ and the centroid of all base atoms, including
    # substituents. The oxDNA base site instead uses just the ring.
    xyz, definitions = site
    fields = ("backbone_position", "base_position", "axis_tangent", "base_normal")
    for field, point in zip(fields, full_landmarks(xyz), strict=True):
        actual = np.asarray(record.get(field), float)
        if actual.shape != (3,) or not np.allclose(actual, point, rtol=0, atol=1e-6):
            raise NativePlacementError("Fitted join atoms disagree with the supplied Full geometry.",
                                       details={"identity": identity, "field": field})
    # Same C1′→ring-centroid mapping as the atom-based oxDNA projection,
    # in nm. Select the ring by residue: purines also contain N1 … C6.
    atoms = {row[0]: point for row, point in zip(definitions, xyz, strict=True)}
    names = PURINE_RING if "N9" in atoms else PYRIMIDINE_RING
    ring = np.array([atoms[name] for name in names])
    center = ring.mean(axis=0)
    normal = center - atoms["C1'"]
    # Order ring neighbours for NADOC's 5′→3′ axis convention, then
    # undo the sign that nuc_conf_line applies to a REVERSE tangent.
    left, right = (-1, 1) if "N9" in atoms else (1, -1)
    tangent = np.cross(ring[left] - ring[0], ring[right] - ring[0])
    length = np.linalg.norm(normal)
    if not np.isfinite(length) or length < 1e-8:
        raise NativePlacementError("Invalid fitted join base direction.", details={"identity": identity})
    normal /= length
    tangent -= tangent.dot(normal) * normal
    length = np.linalg.norm(tangent)
    if not np.isfinite(length) or length < 1e-8:
        raise NativePlacementError("Invalid fitted join ring plane.", details={"identity": identity})
    tangent /= length if identity[2] == "FORWARD" else -length
    cm = center - 0.4 * OXDNA_LENGTH_UNIT * normal
    return {**_physical_record(record), "placement_source": PHYSICAL_SOURCE,
            "miter_particle_frame": True,
            "backbone_position": cm.tolist(),
            "base_position": center.tolist(),
            "base_normal": normal.tolist(), "axis_tangent": tangent.tolist()}


def _save_anchor(anchor_frames, identity, record, position, normal, tangent):
    old_normal = np.asarray(record["base_normal"], float)
    original = np.asarray(record["axis_tangent"], float)
    old_z = original - np.dot(original, old_normal) * old_normal
    old_z /= np.linalg.norm(old_z)
    old_frame = np.column_stack([old_normal, np.cross(old_z, old_normal), old_z])
    physical_frame = np.column_stack([normal, np.cross(tangent, normal), tangent])
    anchor_frame = (np.asarray(record["backbone_position"], float),
                    position, physical_frame @ old_frame.T)
    anchor_frames[identity] = anchor_frame
    if identity[3] == 0:
        anchor_frames[identity[:3]] = anchor_frame


def native_full_to_oxdna_geometry(design, geometry):
    """Return physical records; reject native records with missing or stale sites.

The source metadata is a contract, not a hint. A caller authoring an arbitrary
physical fold must first convert to physical records, then move those records.
An unknown named landmark cannot silently be written into a CM column.
"""
    from backend.physics.oxdna_cpd import physical_geometry
    geometry = physical_geometry(design, list(geometry))
    out = []
    anchor_frames = {}
    native_extensions = set()
    miters = None
    needs_anchors = any(r.get("placement_source") == "native-full-extension-v1" for r in geometry)
    for record in geometry:
        source = record.get("placement_source")
        if source == 'corner-seam-o5-v1':
            # The Corner fit moves only flexible backbone atoms at duplex tips.
            # oxDNA has a rigid nucleotide particle: its calibrated frame comes
            # from the unchanged duplex site, not from the displaced O5′ atom.
            # Validate that original site through the same strict native path.
            record = {**record, 'placement_source': SOURCE,
                      'backbone_position': record.get('corner_native_backbone')}
            source = SOURCE
        if source in (None, PHYSICAL_SOURCE):
            if "helical_site" in record or any(key.startswith("slab_") for key in record):
                raise NativePlacementError("Physical input carries stale native placement metadata.")
            out.append(record)
            continue
        if source == "chemical-modification-v1":
            # Non-DNA labels have no row in the oxDNA nucleotide order.
            continue
        if source == "native-full-extension-v1":
            native_extensions.add((record["helix_id"], record["bp_index"], record["direction"]))
            out.append({**_physical_record(record), "placement_source": PHYSICAL_SOURCE})
            continue
        identity = (record.get("helix_id"), record.get("bp_index"), record.get("direction"), record.get("copy_k", 0))
        if source == "authored-residue-o5-v1" and identity[3] == 0:
            if miters is None:
                miters = _miter_atoms(design)
            if identity[:3] in miters:
                particle = _miter_particle(record, miters[identity[:3]], identity)
                if needs_anchors:
                    _save_anchor(anchor_frames, identity, record, np.asarray(particle["backbone_position"]),
                                 np.asarray(particle["base_normal"]), np.asarray(particle["axis_tangent"]))
                out.append(particle)
                continue
        if source != SOURCE:
            raise UnsupportedOxdnaPlacementError("No calibrated oxDNA conversion for this placement source.",
                                       details={"identity": identity, "source": source})
        try:
            site = record["helical_site"]
            origin = np.asarray(site["axis_point"], float)
            radial = np.asarray(site["radial_hat"], float)
            tangent = np.asarray(record["axis_tangent"], float)
            groove, roll, azimuth = (float(site[key]) for key in
                                     ("groove_offset_rad", "phase_roll_rad", "azimuth_rad"))
            reverse = record["direction"] == "REVERSE"
            if (record["direction"] not in ("FORWARD", "REVERSE")
                    or any(value.shape != (3,) for value in (origin, radial, tangent))
                    or not all(math.isfinite(value) for value in (groove, roll, azimuth))):
                raise ValueError("Malformed transported site")
            delta = groove if reverse else 0.0
            forward = math.cos(delta) * radial - math.sin(delta) * np.cross(tangent, radial)
            expected = positions_in_native_frame(origin, forward, tangent, np.asarray(reverse))
            for field, value in zip(("backbone_position", "base_position", "base_normal"), expected, strict=True):
                actual = np.asarray(record[field], float)
                if (actual.shape != (3,) or not np.all(np.isfinite(actual))
                        or not np.allclose(actual, value, rtol=0, atol=1e-8)):
                    raise NativePlacementError("Native Full coordinates disagree with their transported site.",
                        details={"identity": identity, "field": field,
                                 "expected": value.tolist(), "actual": actual.tolist()})
        except (KeyError, TypeError, ValueError) as error:
            if isinstance(error, NativePlacementError):
                raise
            raise NativePlacementError("Native Full needs complete transported-site metadata for oxDNA.",
                                       details={"identity": identity}) from error

        # Remove only the display's named phase convention. The geometric layer's
        # published radius/groove and the physical frame calibration stay unchanged.
        physical_radial = math.cos(roll) * radial - math.sin(roll) * np.cross(tangent, radial)
        physical_forward = math.cos(roll) * forward - math.sin(roll) * np.cross(tangent, forward)
        physical_reverse = (math.cos(groove) * physical_forward
                            + math.sin(groove) * np.cross(tangent, physical_forward))
        normal = physical_reverse - physical_forward
        length = float(np.linalg.norm(normal))
        if not math.isfinite(length) or length < 1e-9:
            raise NativePlacementError("Transported site has a degenerate physical groove.",
                                       details={"identity": identity, "groove_offset_rad": groove})
        normal /= length
        if reverse:
            normal = -normal
        position = origin + HELIX_RADIUS * physical_radial
        if needs_anchors:
            _save_anchor(anchor_frames, identity, record, position, normal, tangent)
        out.append({**_physical_record(record), "placement_source": PHYSICAL_SOURCE,
                    "backbone_position": position.tolist(),
                    "base_position": (position + BASE_DISPLACEMENT * normal).tolist(),
                    "base_normal": normal.tolist()})

    # Carry a native extension's entire arc in its own anchor's local frame.
    # The native base-ring normal includes a real axial component; translating
    # alone would leave the old O5/normal convention in the physical tail and
    # change its anchor bond. The resolver then solves physical a1/a3 frames.
    if native_extensions:
        from backend.physics.oxdna_interface import extension_beads

        extension_frames = {key: anchor_frames[anchor] for key, anchor, _end in extension_beads(design)
                            if anchor in anchor_frames and key in native_extensions}
        missing = native_extensions - extension_frames.keys()
        if missing:
            raise NativePlacementError("Native extensions require their own native anchor frame for oxDNA conversion.",
                details={"unconverted_extensions": sorted(missing), "source": "native-full-extension-v1"})
        for record in out:
            key = (record["helix_id"], record["bp_index"], record["direction"])
            if key in extension_frames:
                old_origin, origin, rotation = extension_frames[key]
                for field in ("backbone_position", "base_position"):
                    if field in record:
                        record[field] = (origin + rotation @ (np.asarray(record[field], float)-old_origin)).tolist()
                for field in ("base_normal", "axis_tangent"):
                    if field in record:
                        record[field] = (rotation @ np.asarray(record[field], float)).tolist()
    return out
