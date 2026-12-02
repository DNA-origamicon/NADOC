"""Experimental opposed Corner joins for already routed right-angle interfaces.

Selections and existing directed junctions define the topology. The miter is a
read-only query of native rigid atoms; all edits use ordinary routing commands.
"""

from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class CornerJoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["corner"]
    algorithm_version: Literal[1, 2, 3] = 3
    preserve_scaffold_caps: bool = False
    fixed_cluster_id: str
    moving_cluster_id: str
    outward_nm: float = Field(default=0.2, ge=0, le=1, allow_inf_nan=False)
    expected_design_id: str
    expected_revision: int
    preview_token: str | None = None


def endpoint(link, end):
    return (
        getattr(link, end + "_helix_id"),
        getattr(link, end + "_bp"),
        getattr(link, end + "_direction").value,
    )


def free_end(design, key, end):
    matches = []
    for strand in design.strands:
        domain = strand.domains[-1 if end == "3p" else 0]
        bp = domain.end_bp if end == "3p" else domain.start_bp
        if (domain.helix_id, bp, domain.direction.value) == key:
            matches.append(strand)
    if len(matches) != 1:
        raise ValueError(
            "Corner Join requires a unique directed free end at every seam."
        )
    return matches[0]


def seam_inputs(design, body):
    if body.preserve_scaffold_caps and body.algorithm_version < 3:
        raise ValueError("Preserving scaffold caps requires Corner Join version 3.")
    clusters = {c.id: c for c in design.cluster_transforms}
    if body.fixed_cluster_id == body.moving_cluster_id:
        raise ValueError("Choose two different clusters.")
    try:
        fixed, moving = (
            clusters[i] for i in (body.fixed_cluster_id, body.moving_cluster_id)
        )
    except KeyError as exc:
        raise ValueError("The selected cluster no longer exists.") from exc
    if getattr(fixed, "parent_cluster_id", None) or getattr(moving, "parent_cluster_id", None):
        raise ValueError(
            "Experimental Corner Join currently requires top-level clusters."
        )
    fh, mh = set(fixed.helix_ids), set(moving.helix_ids)
    if not fh or not mh or fh & mh:
        raise ValueError("Corner Join requires disjoint, nonempty helix clusters.")
    links = [
        f
        for f in design.forced_ligations
        if (f.three_prime_helix_id in fh and f.five_prime_helix_id in mh)
        or (f.three_prime_helix_id in mh and f.five_prime_helix_id in fh)
    ]
    if not links or len(links) > 64:
        raise ValueError(
            "Select an existing routed 90° interface (1–64 directed seams)."
        )

    def scaffold(key):
        h, bp, dr = key
        return any(
            s.is_scaffold
            and any(
                d.helix_id == h
                and d.direction.value == dr
                and min(d.start_bp, d.end_bp) <= bp <= max(d.start_bp, d.end_bp)
                for d in s.domains
            )
            for s in design.strands
        )

    rows = []
    for link in links:
        a, b = endpoint(link, "three_prime"), endpoint(link, "five_prime")
        if scaffold(a) != scaffold(b):
            raise ValueError("A seam mixes scaffold and staple routing.")
        rows.append(dict(a=a, b=b, scaffold=scaffold(a), source_id=link.id))
    # An opened scaffold seam is recoverable only from its unique paired staple.
    connected = {
        k[0] for r in rows if r["scaffold"] for k in (r["a"], r["b"]) if k[0] in mh
    }
    for hid in sorted(mh - connected):
        pairs = [r for r in rows if not r["scaffold"] and hid in (r["a"][0], r["b"][0])]
        if len(pairs) != 1:
            raise ValueError(
                "Each moving helix needs a scaffold seam or one unambiguous paired staple seam."
            )
        r = pairs[0]

        def complement(k):
            return (k[0], k[1], "REVERSE" if k[2] == "FORWARD" else "FORWARD")

        if body.preserve_scaffold_caps:
            from backend.core.corner_join_scope import has_scaffold_cap
            moving_key = next(complement(k) for k in (r["a"], r["b"]) if k[0] == hid)
            if has_scaffold_cap(design, moving_key, mh):
                continue
        rows.append(
            dict(
                a=complement(r["b"]),
                b=complement(r["a"]),
                scaffold=True,
                source_id="paired-scaffold:" + r["source_id"],
            )
        )
    return fixed, moving, rows


def propose_corner_join(design, body, *, identity_seed):
    from backend.api.part_proof_commands import execute
    from backend.core.atomistic import (
        build_atomistic_model,
        VDW_RADIUS,
        DEFAULT_VDW_RADIUS,
    )
    from backend.core.corner_tip_support import FLEXIBLE_PHOSPHATE_ATOMS
    from backend.core.corner_topology import corner_output_id
    from backend.core.corner_junction_geometry import native_seam_candidate
    from backend.core.design_geometry import _geometry_for_design
    from backend.core.cluster_join import join_preview_token
    from backend.core.topology_integrity import (
        domain_order_errors,
        occupancy_errors,
        junction_errors,
    )

    if not isinstance(body, CornerJoinRequest):
        body = CornerJoinRequest.model_validate(body)
    fixed, moving, rows = seam_inputs(design, body)
    mh = set(moving.helix_ids)
    result, steps = design, []

    def step(kind, **params):
        nonlocal result
        params["_proof_version"] = 1
        result = execute(kind, result, params)
        steps.append(dict(kind=kind, params=params))

    geom = {
        (r["helix_id"], r["bp_index"], r["direction"]): r
        for r in _geometry_for_design(design)
    }
    pairs = []
    for row in rows:
        if not row["scaffold"]:
            continue
        host, shaft = (
            (row["a"], row["b"]) if row["a"][0] not in mh else (row["b"], row["a"])
        )

        # A restored seam's exact bp may differ by a small prior end resize.
        def nearest(key):
            candidates = [
                k
                for k in geom
                if k[0] == key[0] and k[2] == key[2] and abs(k[1] - key[1]) <= 3
            ]
            if not candidates:
                raise ValueError("Missing native geometry at a selected seam.")
            return geom[min(candidates, key=lambda k: abs(k[1] - key[1]))]

        hg, sg = nearest(host), nearest(shaft)
        hp, sp = (
            np.array(hg["helical_site"]["axis_point"]),
            np.array(sg["helical_site"]["axis_point"]),
        )
        hu, su = np.array(hg["axis_tangent"]), np.array(sg["axis_tangent"])
        if abs(np.dot(hu, su)) > 0.01:
            raise ValueError(
                "Experimental Corner Join requires perpendicular straight helix axes."
            )
        occupied = [k[1] for k in geom if k[0] == shaft[0]]
        shaft_low = True
        if body.algorithm_version >= 2:
            from backend.core.corner_join_scope import tip_direction
            shaft_low, su = tip_direction(shaft[1], occupied, su)
        elif shaft[1] > min(occupied) + 3:
            raise ValueError(
                "Experimental Corner Join currently supports low-bp shaft tips."
            )
        t, u = np.linalg.lstsq(np.column_stack((hu, -su)), sp - hp, rcond=None)[0]
        center = hp + t * hu
        if np.linalg.norm(center - (sp + u * su)) > 0.15:
            raise ValueError("Selected helix axes do not meet at a coplanar corner.")
        left = bool(np.dot(hp - center, hu) < 0)
        normal = su + (hu if left else -hu)
        normal /= np.linalg.norm(normal)
        pairs.append(
            dict(
                host=host, shaft=shaft, left=left, center=center, normal=normal, axis=su,
                shaft_low=shaft_low,
            )
        )
    if not pairs or any(np.dot(p["axis"], pairs[0]["axis"]) < 0.999 for p in pairs):
        raise ValueError(
            "Moving helices must have parallel, consistently oriented axes."
        )
    delta = body.outward_nm * pairs[0]["axis"]
    step(
        "cluster_op",
        cluster_id=moving.id,
        translation=(np.array(moving.translation) + delta).tolist(),
        rotation=list(moving.rotation),
        pivot=list(moving.pivot),
    )
    model = build_atomistic_model(result)
    atoms = {}
    for a in model.atoms:
        if not a.crossover_id and a.name not in FLEXIBLE_PHOSPHATE_ATOMS:
            atoms.setdefault(a.helix_id, []).append(a)
    targets, cuts = {}, []
    for p in pairs:
        host, shaft, left = p["host"], p["shaft"], p["left"]

        # Translation along the shaft axis leaves its intersection unchanged.
        def support(hid, radius_sign):
            out = {}
            for a in atoms.get(hid, []):
                value = np.dot(
                    np.array([a.x, a.y, a.z]) - p["center"], p["normal"]
                ) + radius_sign * VDW_RADIUS.get(a.element, DEFAULT_VDW_RADIUS)
                out[a.bp_index] = (max if radius_sign == 1 else min)(
                    out.get(a.bp_index, -np.inf if radius_sign == 1 else np.inf), value
                )
            return out

        hs, ss = support(host[0], 1), support(shaft[0], -1)
        possible = [
            bp
            for bp in hs
            if abs(bp - host[1]) <= 12
            and all(v <= 1e-9 for k, v in hs.items() if (k <= bp if left else k >= bp))
        ]
        tips = [
            bp
            for bp in ss
            if abs(bp - shaft[1]) <= 12
            and all(v >= -1e-9 for k, v in ss.items()
                    if (k >= bp if p["shaft_low"] else k <= bp))
        ]
        if not possible or not tips:
            raise ValueError(
                "No bounded, clash-separated miter cut fits the selected interface."
            )
        hb = max(possible) if left else min(possible)
        sb = min(tips) if p["shaft_low"] else max(tips)
        targets[host[0], left] = hb
        targets[shaft[0], p["shaft_low"]] = sb
        cuts.append(
            dict(
                host_helix_id=host[0],
                shaft_helix_id=shaft[0],
                left=left,
                host_bp=hb,
                shaft_bp=sb,
                center_nm=p["center"].tolist(),
                normal=p["normal"].tolist(),
            )
        )
    for row in rows:
        if not row["source_id"].startswith("paired-scaffold:"):
            step("forced-ligation-delete", fl_id=row["source_id"])
    # Choose the scaffold end first so duplex growth retains paired-base semantics.
    for (hid, left), target in targets.items():
        relevant = [
            p
            for p in pairs
            if p["shaft"][0] == hid or (p["host"][0] == hid and p["left"] == left)
        ]
        key = relevant[0]["shaft"] if hid in mh else relevant[0]["host"]
        for dr in (key[2], "REVERSE" if key[2] == "FORWARD" else "FORWARD"):
            ends = []
            for s in result.strands:
                for end, d in (("5p", s.domains[0]), ("3p", s.domains[-1])):
                    bp = d.start_bp if end == "5p" else d.end_bp
                    if (
                        d.helix_id == hid
                        and d.direction.value == dr
                        and abs(bp - key[1]) <= 3
                    ):
                        ends.append((s.id, end, bp))
            if len(ends) != 1:
                raise ValueError(
                    "Miter trimming requires one free duplex end per direction."
                )
            sid, end, bp = ends[0]
            if target != bp:
                step(
                    "strand-end-resize",
                    entries=[
                        dict(strand_id=sid, helix_id=hid, end=end, delta_bp=target - bp)
                    ],
                )

    def remap(key):
        hid, bp, dr = key
        if hid in mh:
            pair = next((p for p in pairs if p["shaft"][0] == hid), None)
            if pair is None and body.preserve_scaffold_caps:
                return key
            return hid, targets[hid, pair["shaft_low"]], dr
        matches = [p for p in pairs if p["host"][0] == hid]
        if matches:
            side = min(matches, key=lambda p: abs(p["host"][1] - bp))["left"]
            return hid, targets[hid, side], dr
        return key  # Preserve exceptional rear-layer staple attachments exactly.

    seam_ids = []
    for row in rows:
        a, b = remap(row["a"]), remap(row["b"])
        sa, sb = free_end(result, a, "3p"), free_end(result, b, "5p")
        if sa.id == sb.id:
            raise ValueError("Corner Join would close a strand onto itself.")
        identity = corner_output_id(identity_seed, "seam", row["source_id"])
        step(
            "forced-ligation-create",
            _fl_id=identity,
            three_prime_strand_id=sa.id,
            five_prime_strand_id=sb.id,
        )
        seam_ids.append(identity)
    geom = {
        (r["helix_id"], r["bp_index"], r["direction"]): r
        for r in _geometry_for_design(result)
    }
    bridges = []
    for link in result.forced_ligations:
        if link.id not in seam_ids:
            continue
        a, b = endpoint(link, "three_prime"), endpoint(link, "five_prime")
        candidates = [
            native_seam_candidate(geom[a], geom[b], "T" * n) for n in range(1, 9)
        ]
        viable = [c for c in candidates if c.max_backbone_length_nm <= 0.68]
        if not viable:
            raise ValueError(
                "No Corner insert of 1–8 bases satisfies the native bridge screen."
            )
        chosen = min(viable, key=lambda c: (len(c.sequence), c.max_backbone_length_nm))
        step("forced-ligation-extra-bases", fl_id=link.id, sequence=chosen.sequence)
        bridges.append(
            dict(
                id=link.id,
                from_endpoint=a,
                to_endpoint=b,
                extra_bases=len(chosen.sequence),
                points=[geom[a]["backbone_position"], geom[b]["backbone_position"]],
            )
        )
    if body.algorithm_version >= 2:
        from backend.core.corner_join_scope import interface_scaffold
        scaffold = interface_scaffold(result, set(fixed.helix_ids) | mh)
        step("assign-scaffold-sequence", scaffold_name="M13mp18", strand_id=scaffold.id)
    else:
        step("assign-scaffold-sequence", scaffold_name="M13mp18")
    step("assign-staple-sequences")
    for check in (domain_order_errors, occupancy_errors, junction_errors):
        errors = check(result)
        if errors:
            raise ValueError(f"Corner Join routing failed: {errors}")
    if body.algorithm_version == 1 and len(result.scaffolds()) != 1:
        raise ValueError("Corner Join must produce one continuous scaffold.")
    if result.crossovers != design.crossovers:
        raise ValueError("Corner Join would alter protected existing crossovers.")
    matrix = np.eye(4)
    matrix[:3, 3] = delta
    token = join_preview_token(design, body)
    return result, dict(
        valid=True,
        errors=[],
        warnings=["Experimental: torque resistance has not been measured."],
        token=token,
        preview_token=token,
        design_id=design.id,
        revision=body.expected_revision,
        scaffold_count_before=len(design.scaffolds()),
        scaffold_count_after=len(result.scaffolds()),
        bridges=bridges,
        added_connector_nt=sum(b["extra_bases"] for b in bridges),
        cuts=cuts,
        construction_steps=steps,
        donor_world_delta=matrix.flatten(order="F").tolist(),
    )
