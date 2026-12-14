"""Explicit hull-face selection and rigid placement for native corner joins."""

from typing import Literal
import numpy as np
from pydantic import Field
from scipy.spatial.transform import Rotation
from backend.core.cluster_join_t import TCornerJoinRequest, propose_t_join
from backend.core.cluster_join import _geometry, _scope_reason, join_preview_token
from backend.core.corner_routing import occupied_duplex_spans


class EndSideJoinRequest(TCornerJoinRequest):
    algorithm_version: Literal[1, 2, 3, 4, 5, 6] = 4
    method: Literal["end_to_side"]
    side_face: str = Field(pattern=r"^(row[-+]|column[-+]|hc-(?:[0-9]|1[01]))$")
    end_face: Literal["start", "end"]
    attachment_bp: int | None = Field(default=None, strict=True)
    quarter_turns: int = Field(default=0, strict=True, ge=0, le=3)
    rotation_deg: int | None = Field(default=None, strict=True, ge=0, lt=360)
    intersection_angle_deg: float = Field(default=90., ge=60., le=120.)


def frame(design, cluster, *, include_footprints=False):
    if design.lattice_type.value == 'HONEYCOMB':
        from backend.core.join_honeycomb import frame as honeycomb_frame
        return honeycomb_frame(design, cluster, include_footprints=include_footprints)
    if design.lattice_type.value != "SQUARE":
        raise ValueError("End to side currently supports square lattices only.")
    reason = _scope_reason(design, cluster)
    if reason:
        raise ValueError(reason)
    spans = occupied_duplex_spans(s for s in design.strands if not s.is_reference)
    ids = cluster.helix_ids
    if not ids or any(h not in spans for h in ids):
        raise ValueError("Select a cluster with occupied duplexes on every helix.")
    helices = [design.find_helix(h) for h in ids]
    if any(h.grid_pos is None or h.loop_skips or h.native_residues for h in helices):
        raise ValueError("Select straight, unmodified square-lattice beams.")
    lo, hi = max(spans[h][0] for h in ids), min(spans[h][1] for h in ids)
    if hi <= lo:
        raise ValueError("The beam needs a common occupied bp interval.")
    geo = _geometry(design, set(ids))
    points = np.array([geo[h, lo, "FORWARD"][1] for h in ids])
    ends = np.array([geo[h, hi, "FORWARD"][1] for h in ids])
    axis = np.mean(ends - points, axis=0) / (hi - lo)
    rise = np.linalg.norm(axis)
    axis /= rise
    grid = np.array([h.grid_pos for h in helices])
    fit = np.column_stack([np.ones(len(ids)), grid])
    narrow = np.linalg.matrix_rank(fit) != 3
    if narrow:
        if not include_footprints:
            raise ValueError("Face selection needs at least two occupied rows and columns.")
        # One row cannot define its own normal. Verify its native square frame
        # against the actual positions, including the cluster's rigid pose.
        rotation = Rotation.from_quat(cluster.rotation).as_matrix()
        row, col = rotation[:, 1], rotation[:, 0]
        coeff = np.array([points[0] - 2.25 * (grid[0, 0] * row + grid[0, 1] * col),
                          2.25 * row, 2.25 * col])
    else:
        coeff = np.linalg.lstsq(fit, points, rcond=None)[0]
        row, col = coeff[1] / np.linalg.norm(coeff[1]), coeff[2] / np.linalg.norm(coeff[2])
    if (
        not np.allclose(fit @ coeff, points, atol=0.01)
        or abs(row @ col) > 1e-5
        or abs(row @ axis) > 1e-5
        or abs(col @ axis) > 1e-5
        or not np.allclose(ends - points, (hi - lo) * rise * axis, atol=0.01)
    ):
        raise ValueError("Face selection requires straight rectangular lattice beams.")
    rows, cols = [len(set(grid[:, i])) for i in (0, 1)]
    irregular = narrow or rows * cols != len(ids)
    if irregular and not include_footprints:
        raise ValueError("Face selection requires a complete rectangular lattice.")
    center = points.mean(axis=0)
    if include_footprints:
        # Center the bounding lattice, not the occupied-site centroid.
        center = np.r_[1., (grid.min(0) + grid.max(0)) / 2] @ coeff
    faces = []
    for name, normal in [
        ("row-", -row),
        ("row+", row),
        ("column-", -col),
        ("column+", col),
    ]:
        distance = max((points - center) @ normal) + 1.125
        faces.append(
            dict(
                id=name,
                kind="side",
                normal=normal.tolist(),
                center=(
                    center + axis * rise * (hi - lo) / 2 + normal * distance
                ).tolist(),
            )
        )
    for name, normal, bp in [("start", -axis, lo), ("end", axis, hi)]:
        faces.append(
            dict(
                id=name,
                kind="end",
                normal=normal.tolist(),
                center=(center + axis * rise * (bp - lo)).tolist(),
            )
        )
    return dict(
        cluster=cluster,
        phase_only=irregular,
        axis=axis,
        row=row,
        column=col,
        center=center,
        rise=rise,
        lo=lo,
        hi=hi,
        faces=faces,
        display_axes=[
            dict(
                helix_id=h,
                start=geo[h, spans[h][0], "FORWARD"][1].tolist(),
                end=geo[h, spans[h][1], "FORWARD"][1].tolist(),
            )
            for h in ids
        ],
    )


def face_catalog(design):
    from backend.core.join_t_matcher import direction_rules, scaffold_directions

    spans = occupied_duplex_spans(s for s in design.strands if not s.is_reference)
    directions = scaffold_directions(design, spans)
    from backend.core.phase_join_routing import last_return_sites

    entries = []
    by_id = {h.id: h for h in design.helices}
    for cluster in design.cluster_transforms:
        try:
            f = frame(design, cluster, include_footprints=True)
            returns = {}
            if design.lattice_type.value == "SQUARE":
                returns = last_return_sites([by_id[k] for k in cluster.helix_ids])
            entries.append(
                dict(
                    cluster_id=cluster.id,
                    name=cluster.name,
                    eligible=True,
                    phase_only=bool(f.get("phase_only", False)),
                    lattice_type=design.lattice_type.value,
                    depth_step=.5 if design.lattice_type.value == 'HONEYCOMB' else 1,
                    rotation_step_deg=30 if design.lattice_type.value == 'HONEYCOMB' else 90,
                    selection_hull=f.get('selection_hull'),
                    faces=f["faces"],
                    display_frame=dict(
                        axis=f["axis"].tolist(),
                        row=f["row"].tolist(),
                        rise=float(f["rise"]),
                        axes=[dict(a, scaffold_direction=directions.get(a['helix_id']),
                                   **({"last_returns": returns[a["helix_id"]]} if returns else {}))
                              for a in f["display_axes"]],
                    ),
                    min_bp=f["lo"],
                    max_bp=f["hi"],
                    midpoint_bp=(f["lo"] + f["hi"]) // 2,
                )
            )
        except (ValueError, KeyError) as exc:
            entries.append(
                dict(
                    cluster_id=cluster.id,
                    name=cluster.name,
                    eligible=False,
                    faces=[],
                    reason=str(exc),
                )
            )
    return dict(design_id=design.id, lattice_type=design.lattice_type.value,
                clusters=entries, direction_rules=direction_rules())


def place_end_side(design, body):
    """Compose an ordinary cluster transform; never edit derived atom positions."""
    from backend.api.part_proof_commands import execute

    if not isinstance(body, EndSideJoinRequest):
        body = EndSideJoinRequest.model_validate(body)
    clusters = {c.id: c for c in design.cluster_transforms}
    if body.fixed_cluster_id == body.moving_cluster_id:
        raise ValueError("Choose two different clusters.")
    if any(i not in clusters for i in (body.fixed_cluster_id, body.moving_cluster_id)):
        raise ValueError("A selected cluster no longer exists.")
    host, stem = [
        frame(design, clusters[i])
        for i in (body.fixed_cluster_id, body.moving_cluster_id)
    ]
    side = next((f for f in host['faces'] if f['id'] == body.side_face), None)
    if side is None:
        raise ValueError('Choose a side face from the selected cluster.')
    if (design.lattice_type.value == 'HONEYCOMB') != (body.algorithm_version == 6):
        raise ValueError('Honeycomb End to side requires algorithm 6; square lattices use algorithms 1–5.')
    from backend.core.join_honeycomb import roll_degrees
    roll = roll_degrees(body, design.lattice_type.value)
    end = next(f for f in stem["faces"] if f["id"] == body.end_face)
    bp = (
        body.attachment_bp
        if body.attachment_bp is not None
        else (host["lo"] + host["hi"]) // 2
    )
    if not host["lo"] <= bp <= host["hi"]:
        raise ValueError(
            f"Attachment bp must be between {host['lo']} and {host['hi']}."
        )
    normal = np.array(side["normal"])
    target_axis = normal * (1 if body.end_face == "start" else -1)
    transverse = host['axis']
    if body.algorithm_version >= 5:
        from backend.library.join_angle_tables import angle_key
        angle_key(body.intersection_angle_deg)
        angle = np.deg2rad(body.intersection_angle_deg)
        away = np.cos(angle) * host['axis'] + np.sin(angle) * normal
        target_axis = away * (1 if body.end_face == 'start' else -1)
        transverse = host['axis'] - target_axis * (target_axis @ host['axis'])
        transverse /= np.linalg.norm(transverse)
    elif body.intersection_angle_deg != 90:
        raise ValueError('Oblique intersection angles require Join algorithm 5.')
    # Use a right-handed frame independent of lattice row sign conventions.
    source = np.column_stack(
        [stem["row"], np.cross(stem["axis"], stem["row"]), stem["axis"]]
    )
    target = np.column_stack(
        [transverse, np.cross(target_axis, transverse), target_axis]
    )
    rotation = (
        Rotation.from_rotvec(target_axis * np.deg2rad(roll)).as_matrix()
        @ target
        @ source.T
    )
    target_center = np.array(side["center"]) + host["axis"] * host["rise"] * (
        bp - (host["lo"] + host["hi"]) / 2
    )
    translation = target_center - rotation @ np.array(end["center"])
    c = stem["cluster"]
    pivot = np.array(c.pivot)
    pose = dict(
        cluster_id=c.id,
        rotation=Rotation.from_matrix(
            rotation @ Rotation.from_quat(c.rotation).as_matrix()
        )
        .as_quat()
        .tolist(),
        translation=(
            rotation @ (pivot + np.array(c.translation)) + translation - pivot
        ).tolist(),
        pivot=c.pivot,
        _proof_version=1,
    )
    matrix = np.eye(4)
    matrix[:3, :3] = rotation
    matrix[:3, 3] = translation
    return execute("cluster_op", design, pose), dict(
        valid=True,
        design_id=design.id,
        revision=body.expected_revision,
        method=body.method,
        donor_world_delta=matrix.flatten(order="F").tolist(),
        donor_helix_ids=c.helix_ids,
        attachment_bp=bp,
        side_face=body.side_face,
        end_face=body.end_face,
        quarter_turns=body.quarter_turns,
        **({'rotation_deg': roll} if body.rotation_deg is not None or body.algorithm_version == 6 else {}),
        construction_steps=[dict(kind="cluster_op", params=pose)],
        intersection_angle_deg=body.intersection_angle_deg,
    )


def propose_end_side(design, body, *, identity_seed):
    if not isinstance(body, EndSideJoinRequest):
        body = EndSideJoinRequest.model_validate(body)
    posed, placement = place_end_side(design, body)
    values = {
        k: v
        for k, v in body.model_dump().items()
        if k in TCornerJoinRequest.model_fields
    }
    values["method"] = "corner_t"
    candidate, report = propose_t_join(posed, values, identity_seed=identity_seed)
    delta = np.array(report["donor_world_delta"]).reshape((4, 4), order="F") @ np.array(
        placement["donor_world_delta"]
    ).reshape((4, 4), order="F")
    report.update(
        method=body.method,
        donor_world_delta=delta.flatten(order="F").tolist(),
        attachment_bp=placement["attachment_bp"],
        side_face=body.side_face,
        end_face=body.end_face,
        quarter_turns=body.quarter_turns,
        **({'rotation_deg': placement['rotation_deg']} if 'rotation_deg' in placement else {}),
        token=join_preview_token(design, body),
        intersection_angle_deg=body.intersection_angle_deg,
        preview_token=join_preview_token(design, body),
        construction_steps=placement["construction_steps"]
        + report["construction_steps"],
    )
    return candidate, report


def end_side_arrangements(design, body):
    from backend.core.join_t_plan import plan_t_layers
    from backend.core.join_t_matcher import arrangement_catalog

    posed, placement = place_end_side(design, body)
    plan = plan_t_layers(posed, body, match=False)
    return dict(
        valid=True,
        design_id=design.id,
        revision=body.expected_revision,
        **arrangement_catalog(
            posed, plan, plan.get("depth_slices", body.corner_depth), version=body.algorithm_version
        ),
    )
