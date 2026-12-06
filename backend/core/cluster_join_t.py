"""Depth-controlled opposed corners plus short connections at a T interface."""

from typing import Literal
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictFloat, model_validator
from backend.core.join_t_plan import plan_t_layers, grouped
from backend.core.join_t_routing import route_t_join


class TCornerJoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    method: Literal["corner_t"]
    algorithm_version: Literal[1, 2, 3, 4, 5, 6] = 1
    corner_library_sha256: str | None = Field(default=None, pattern=r'^[0-9a-f]{64}$')
    arrangement_id: str | None = Field(default=None, max_length=2048)
    fixed_cluster_id: str
    moving_cluster_id: str
    corner_depth: StrictInt | StrictFloat = Field(default=1, ge=0.5, le=32)
    short_connection_offset_bp: int = Field(default=0, strict=True, ge=-4, le=4)
    max_bridge_nt: int = Field(default=8, strict=True, ge=1, le=16)
    corner_candidate_indices: dict[str, StrictInt] = Field(default_factory=dict, max_length=256)
    seam_insert_counts: dict[str, StrictInt] = Field(default_factory=dict, max_length=4096)
    expected_design_id: str
    expected_revision: int
    preview_token: str | None = None

    @model_validator(mode='after')
    def bind_corner_library(self):
        if self.algorithm_version < 6 and type(self.corner_depth) is not int:
            raise ValueError('Square Join corner depth must be a whole number of layers.')
        if self.corner_depth * 2 != int(self.corner_depth * 2):
            raise ValueError('Honeycomb Join depth advances in 0.5-layer increments.')
        if any(not 1 <= n <= self.max_bridge_nt for n in self.seam_insert_counts.values()):
            raise ValueError('Selected seam counts must fit the unpaired-base limit.')
        if self.seam_insert_counts and self.algorithm_version < 5:
            raise ValueError('Explicit seam counts require Join algorithm 5.')
        if any(type(i) is not int or not 0 <= i <= 255 for i in self.corner_candidate_indices.values()):
            raise ValueError('Corner candidate indices must be integers from 0 through 255.')
        if self.corner_candidate_indices and self.algorithm_version < 5:
            raise ValueError('Explicit canonical corner candidates require Join algorithm 5.')
        if self.algorithm_version >= 4:
            if self.algorithm_version == 6:
                from backend.library.join_honeycomb_tables import manifest
                digest = manifest()[1]
            elif self.algorithm_version == 5:
                from backend.library.join_angle_tables import manifest
                digest = manifest()[1]
            else:
                from backend.core.join_corner_offsets import table
                digest = table()[1]
            if self.corner_library_sha256 not in (None, digest):
                raise ValueError('Recorded Join canonical offset library is unavailable or changed.')
            self.corner_library_sha256 = digest
        return self


def propose_t_join(design, body, *, identity_seed):
    from backend.api.part_proof_commands import execute
    from backend.core.atomistic import (
        VDW_RADIUS,
        DEFAULT_VDW_RADIUS,
    )
    from backend.core.corner_tip_support import FLEXIBLE_PHOSPHATE_ATOMS
    from backend.core.cluster_join import _geometry, join_preview_token
    from backend.core.corner_topology import corner_output_id
    from backend.core.join_corner import shortest_seam
    from backend.core.sequences import domain_bp_range

    if not isinstance(body, TCornerJoinRequest):
        body = TCornerJoinRequest.model_validate(body)
    plan = plan_t_layers(design, body)
    if body.algorithm_version >= 5:
        from backend.core.join_oblique import candidate_key
        if set(body.corner_candidate_indices) - {candidate_key(p) for p in plan['pairs']}:
            raise ValueError('A selected corner candidate no longer belongs to this arrangement.')
    host, stem = plan["host"], plan["stem"]
    from backend.core.cluster_join_constraints import validate_moving

    validate_moving(design, stem)
    ids = set(host.helix_ids) | set(stem.helix_ids)
    for s in design.strands:
        if not any(d.helix_id in ids for d in s.domains):
            continue
        if s.loops or any(d.overhang_id or d.binds_overhang_id for d in s.domains):
            raise ValueError(
                "T Join cannot reroute strands carrying loops or overhangs."
            )
        if any(d.helix_id not in ids for d in s.domains):
            raise ValueError(
                "T Join requires beams without strand attachments to other clusters."
            )
    if any(o.helix_id in ids for o in design.overhangs):
        raise ValueError("T Join does not yet support overhang-bearing beams.")
    u, v = plan["u"], plan["v"]
    # Preserve orientation and lateral position. Slide only along the stem axis
    # to supply material for miter trimming at the deepest participating layer.
    target_height = (max(p['center'] @ v for p in plan['pairs']) if plan.get('oblique')
                     else plan["host_layers"][plan["deepest_host_layer"]][0]) + 3.0
    tips = [
        max(plan["geo"][h, bp, "FORWARD"][1] @ v for bp in plan["spans"][h])
        for h in stem.helix_ids
    ]
    delta = v * (target_height - min(tips))
    pose = dict(
        cluster_id=stem.id,
        translation=(np.asarray(stem.translation) + delta).tolist(),
        rotation=list(stem.rotation),
        pivot=list(stem.pivot),
        _proof_version=1,
    )
    posed = execute("cluster_op", design, pose)
    geo = _geometry(posed, ids)
    from backend.core.join_construction_cache import cutting_model
    model, corner_ranks = cutting_model(posed)
    offset_library = None
    if body.algorithm_version >= 4:
        from backend.core.join_corner_offsets import SolvedCornerOffsets
        if body.algorithm_version >= 5:
            from backend.core.join_angle_offsets import AngleCornerOffsets
            offset_library = AngleCornerOffsets(model, body.corner_candidate_indices, rank_cache=corner_ranks, family='hc' if body.algorithm_version == 6 else 'square')
        else:
            offset_library = SolvedCornerOffsets(model)
    atoms = {}
    for atom in model.atoms:
        if (
            atom.helix_id in ids
            and not atom.crossover_id
            and atom.name not in FLEXIBLE_PHOSPHATE_ATOMS
        ):
            atoms.setdefault(atom.helix_id, []).append(atom)
    spans = plan["spans"]
    keep = {h: [spans[h]] for h in ids}
    corners, bridges, local = [], [], set()
    roles = {
        (d.helix_id, bp, d.direction.value): s.is_scaffold
        for s in design.strands
        if not s.is_reference
        for d in s.domains
        for bp in domain_bp_range(d)
    }

    def support(hid, center, normal, radius_sign):
        by_bp = {}
        for a in atoms[hid]:
            value = (
                np.array([a.x, a.y, a.z]) - center
            ) @ normal + radius_sign * VDW_RADIUS.get(a.element, DEFAULT_VDW_RADIUS)
            reducer = max if radius_sign == 1 else min
            by_bp[a.bp_index] = reducer(
                by_bp.get(a.bp_index, -np.inf if radius_sign == 1 else np.inf), value
            )
        return by_bp

    def boundary(hid, allowed, toward):
        lo, hi = spans[hid]
        # Retain a contiguous terminal arm containing at least four base pairs.
        runs = []
        for bp in range(lo, hi + 1):
            if not allowed.get(bp, False):
                continue
            if not runs or runs[-1][-1] != bp - 1:
                runs.append([])
            runs[-1].append(bp)
        runs = [r for r in runs if len(r) >= 4 and (r[0] == lo or r[-1] == hi)]
        if not runs:
            raise ValueError(
                "Insufficient duplex material for a clash-separated T miter."
            )
        run = max(runs, key=len)
        tip = max(run, key=lambda bp: geo[hid, bp, "FORWARD"][1] @ toward)
        return (min(run), max(run)), tip

    def connect(h, hb, host_outward, s, sb, role, insert_counts=None):
        # The host arm ends at its inward boundary; strand traversal determines
        # which reciprocal connection runs host→stem and which stem→host.
        from backend.core.join_t_matcher import corner_rails

        stem_axis = geo[s, sb, "FORWARD"][2]
        stem_high = bool(stem_axis @ v > 0)
        for dr, stem_dr, host_from in corner_rails(
            -1 if host_outward @ u < 0 else 1, stem_high
        ):
            a, b = (h, hb, dr), (s, sb, stem_dr)
            if not host_from:
                a, b = b, a
            if a not in roles or b not in roles:
                raise ValueError(
                    "The selected corner has incomplete scaffold/staple coverage."
                )
            if roles[a] != roles[b]:
                raise ValueError(
                    "The face register is not scaffold/staple polarity compatible. Reverse the stem orientation or shift its lattice register."
                )
            count = None if insert_counts is None else insert_counts[0 if host_from else 1]
            count_key = None
            if body.algorithm_version >= 5:
                from backend.core.join_seam_counts import insert_count_key
                count_key = insert_count_key(role, h, s, -1 if host_outward @ u < 0 else 1, dr)
                count = body.seam_insert_counts.get(count_key, count)
            bridge = shortest_seam(a, b, geo, count or 1, count or body.max_bridge_nt)
            bridge.update(
                id=corner_output_id(identity_seed, "seam", repr((a, b))),
                role=role,
                is_scaffold=roles[a],
                strand_kind="scaffold" if roles[a] else "staple",
            )
            bridges.append(bridge)
            if count_key is not None:
                bridge['insert_count_key'] = count_key
            for key in (a, b):
                local.update(
                    (key[0], bp, direction)
                    for bp in range(key[1] - 4, key[1] + 5)
                    for direction in ("FORWARD", "REVERSE")
                )

    host_intervals = {}
    paired_stems = set()
    for pair in plan["pairs"]:
        h, s, side, center = (pair[k] for k in ("host", "stem", "side", "center"))
        from backend.core.join_oblique import corner_plane
        normal = corner_plane(plan, side)
        counts, receipt = None, None
        if offset_library is not None:
            hr, hb, sr, sb, counts, receipt = offset_library.select(pair, plan, geo, support, body.max_bridge_nt)
        else:
            hs, ss = support(h, center, normal, 1), support(s, center, normal, -1)
            hr, hb = boundary(h, {bp: val <= -0.1 for bp, val in hs.items()}, -side * u)
            sr, sb = boundary(s, {bp: val >= 0.1 for bp, val in ss.items()}, v)
        host_intervals.setdefault(h, []).append(hr)
        keep[s] = [sr]
        paired_stems.add(s)
        connect(h, hb, side * u, s, sb, "corner", counts)
        corners.append(
            dict(host_helix_id=h, shaft_helix_id=s, host_bp=hb, shaft_bp=sb, side=side)
        )
        if receipt is not None:
            corners[-1]['canonical_offsets'] = receipt
            if body.algorithm_version >= 5 and any(b.get('insert_count_key') in body.seam_insert_counts for b in bridges[-2:]):
                receipt['native_seam_count_overrides'] = {b['insert_count_key']: b['extra_bases'] for b in bridges[-2:]}
    keep.update(host_intervals)
    # Unconsumed stem layers attach to the first continuous crossbar layer.
    remaining = set(stem.helix_ids) - paired_stems
    if remaining and (
        plan["short_host_layer"] is None
        or plan["short_host_layer"] >= len(plan["host_layers"])
    ):
        raise ValueError(
            "No continuous crossbar layer remains for the inner stem connections; reduce corner depth."
        )
    remaining_order = sorted(
        remaining,
        key=lambda h: (
            round(float(plan["origins"][h] @ plan["w"]), 3),
            float(plan["origins"][h] @ u),
        ),
    )
    short_centers = {}
    for _, row in grouped(
        {h: float(plan["origins"][h] @ plan["w"]) for h in remaining}
    ):
        row.sort(key=lambda h: float(plan["origins"][h] @ u))
        for index in range(0, len(row), 2):
            pair = row[index : index + 2]
            for hid in pair:
                short_centers[hid] = np.mean([plan["origins"][h] for h in pair], axis=0)
    for s in remaining_order:
        hosts = plan["host_layers"][plan["short_host_layer"]][1]
        if plan.get('honeycomb'):
            hosts = [h for _, layer in plan['host_layers'][plan['short_host_layer']:] for h in layer
                     if abs((plan['origins'][h]-plan['origins'][s]) @ plan['w']) <= .05]
            if not hosts:
                raise ValueError('No continuous side helix aligns with an unjoined honeycomb half-layer; reduce depth or change the face/rotation.')
            nearest_layer = min(float(plan['origins'][h] @ plan['host_normal']) for h in hosts)
            hosts = [h for h in hosts if abs(float(plan['origins'][h] @ plan['host_normal'])-nearest_layer) <= .05]
        h = min(
            hosts,
            key=lambda h: abs((plan["origins"][h] - plan["origins"][s]) @ plan["w"]),
        )
        from backend.core.join_oblique import center as intersection_center
        center = intersection_center(plan, h, short_centers[s])
        # Flat cap below the untouched crossbar; screen complete native atoms.
        cap = support(s, center, plan.get('host_normal', v), 1)
        sr, sb = boundary(s, {bp: val <= -1.2 for bp, val in cap.items()}, v)
        keep[s] = [sr]
        candidates = sorted(
            range(spans[h][0] + 4, spans[h][1] - 3),
            key=lambda bp: np.linalg.norm(geo[h, bp, "FORWARD"][1] - center),
        )
        nearest = candidates[0] + body.short_connection_offset_bp
        for hb, side in [
            (nearest + int(side == 1), side)
            for side in (-1, 1)
            if spans[h][0] + 4 <= nearest <= spans[h][1] - 5
        ]:
            old = len(bridges)
            try:
                connect(h, hb, side * u, s, sb, "short")
                break
            except ValueError:
                del bridges[old:]
        else:
            raise ValueError(
                "No short polarity-compatible inner-layer connection fits the insert bound."
            )
    if set(body.seam_insert_counts) - {b.get('insert_count_key') for b in bridges}:
        raise ValueError('A selected seam length no longer belongs to this arrangement.')
    for hid, ranges in keep.items():
        lo, hi = spans[hid]
        for bp in range(lo, hi + 1):
            if not any(a <= bp <= b for a, b in ranges):
                local.update((hid, bp, dr) for dr in ("FORWARD", "REVERSE"))
    if body.algorithm_version >= 3:
        from backend.core.join_t_envelope import check_retained_sections

        check_retained_sections(plan, keep)
    trimmed_ranges = []
    for hid, ranges in keep.items():
        runs = []
        for bp in range(spans[hid][0], spans[hid][1] + 1):
            if any(lo <= bp <= hi for lo, hi in ranges):
                continue
            if not runs or runs[-1][-1] != bp - 1:
                runs.append([])
            runs[-1].append(bp)
        for run in runs:
            trimmed_ranges.append(
                dict(
                    helix_id=hid,
                    start_bp=run[0],
                    end_bp=run[-1],
                    points=[
                        geo[hid, bp, "FORWARD"][1].tolist() for bp in (run[0], run[-1])
                    ],
                )
            )
    result, edits = route_t_join(posed, keep, bridges, local, identity_seed)
    # Every stem duplex must have its requested reciprocal connection.
    covered = {b[side]["helix_id"] for b in bridges for side in ("from", "to")}
    if not set(stem.helix_ids) <= covered:
        raise ValueError("T Join left a stem layer without a connection.")
    from backend.core.join_t_connectivity import reinforce_t

    result, reinforcement_steps = reinforce_t(result, plan, bridges, identity_seed)
    matrix = np.eye(4)
    matrix[:3, 3] = delta
    token = join_preview_token(design, body)
    return result, dict(
        valid=True,
        errors=[],
        warnings=[
            "Local scaffold and staple routing changed; reassign sequences after joining."
        ],
        method="corner_t",
        token=token,
        preview_token=token,
        design_id=design.id,
        revision=body.expected_revision,
        donor_world_delta=matrix.flatten(order="F").tolist(),
        donor_helix_ids=stem.helix_ids,
        corner_depth=body.corner_depth,
        arrangement=plan.get("arrangement"),
        maximum_corner_depth=plan['maximum_corner_depth'],
        cuts=corners,
        retained_intervals=keep,
        trimmed_ranges=trimmed_ranges,
        routing_edits=edits,
        construction_steps=[dict(kind="cluster_op", params=pose), *reinforcement_steps],
        reinforcement_crossovers=len(reinforcement_steps),
        reinforcement_crossover_ids=[
            step["params"]["crossover_id"] for step in reinforcement_steps
        ],
        local_routing_window_bp=(42 if plan.get('honeycomb') else 64) if plan.get('oblique') else 32,
        bridges=bridges,
        added_connector_nt=sum(b["extra_bases"] for b in bridges),
        scaffold_count_before=len(design.scaffolds()),
        scaffold_count_after=len(result.scaffolds()),
    )
