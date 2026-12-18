"""Local Brace frames and selection surfaces for native Revolute hosts."""

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.deformation import deformed_nucleotide_arrays
from backend.core.phase_miter import RISE, PITCH
from backend.core.cluster_join import _scope_reason


def check_source(design):
    stock = {
        hid
        for c in design.cluster_transforms
        if c.id.startswith("brace-")
        for hid in c.helix_ids
    }
    if any(
        op.type != "bend"
        or not op.id.startswith("revolute_")
        or not op.affected_helix_ids
        or op.target_ranges is not None
        for op in design.deformations
        if not (op.type == "sweep" and op.params.fixed_join_ends and op.affected_helix_ids and set(op.affected_helix_ids) <= stock)
    ):
        raise ValueError("Brace supports native Revolute bends only.")
    if any(
        x.process_id != "phase_join_return"
        or not {x.half_a.helix_id, x.half_b.helix_id} <= stock
        for x in design.crossovers
    ) or any(
        not f.id.startswith("phase-zero-") and not stock.intersection((f.three_prime_helix_id, f.five_prime_helix_id))
        for f in design.forced_ligations
    ):
        raise ValueError("Brace requires unrouted hosts.")


def joined_rail(h):
    """One terminal Join plus zero or more side cuts, excluding two-ended braces."""
    lane = h.phase_miter
    return bool(
        lane
        and lane.paired
        and lane.moving
        and not any(p.moving for p in h.brace_ports)
    )


def fixed_hosts(design, sets):
    hosts = sets[0] | sets[1]
    return any(f.id.startswith("phase-zero-") and hosts.intersection((f.three_prime_helix_id,f.five_prime_helix_id)) for f in design.forced_ligations) or any(
        hosts.intersection(op.affected_helix_ids) for op in design.deformations
    ) or any(
        h.id in hosts and (h.brace_ports or h.phase_miter_right or joined_rail(h))
        for h in design.helices
    )


def _frames(design, c, axes):
    """Rigid section transforms sampled from the same axes as the viewport."""
    members = set(c.helix_ids)
    ops = [
        op for op in design.deformations if members.intersection(op.affected_helix_ids)
    ]
    if not ops:
        return None
    if len(ops) != 1 or set(ops[0].affected_helix_ids) != members:
        raise ValueError("Select one complete Revolute cluster.")
    if design.lattice_type.value != "SQUARE":
        raise ValueError("Revolute Brace requires square-lattice hosts.")
    h = axes[0]
    if any(
        a.bp_start
        or a.length_bp != h.length_bp
        or a.loop_skips
        or not np.allclose(
            a.axis_end.to_array() - a.axis_start.to_array(), [0, 0, a.length_bp * RISE]
        )
        for a in axes
    ):
        raise ValueError("Brace requires an untrimmed XY lattice Revolute.")
    raw = deformed_nucleotide_arrays(h, design)
    mask = raw["directions"] == 0
    z = raw["axis_tangents"][mask]
    if not np.array_equal(raw["bp_indices"][mask], np.arange(h.length_bp)):
        raise ValueError("Revolute stations must be continuous.")
    y = np.broadcast_to(Rotation.from_quat(c.rotation).as_matrix()[:, 1], z.shape)
    matrices = np.stack([np.cross(y, z), y, z], axis=2)
    if not np.allclose(np.linalg.det(matrices), 1):
        raise ValueError("Revolute attachment needs a planar bend.")
    rest = h.axis_start.to_array() + np.arange(len(z))[:, None] * [0, 0, RISE]
    return matrices, raw["axis_points"][mask] - np.einsum("ijk,ik->ij", matrices, rest)


def station_pose(design, cluster, axes, bp):
    frames = _frames(design, cluster, axes)
    if frames is None:
        return cluster
    rotations, offsets = frames
    return cluster.model_copy(
        update=dict(
            pivot=[0.0, 0.0, 0.0],
            translation=offsets[bp].tolist(),
            rotation=Rotation.from_matrix(rotations[bp]).as_quat().tolist(),
        )
    )


def add_host_faces(design, catalog):
    for entry, c in zip(catalog["clusters"], design.cluster_transforms, strict=True):
        if not c.helix_ids or _scope_reason(design, c):
            continue
        axes = [design.find_helix(k) for k in c.helix_ids]
        if any(
            h.phase_miter
            and h.phase_miter.paired
            and h.phase_miter.moving
            and not joined_rail(h)
            for h in axes
        ):
            entry["brace_eligible"] = False
            continue
        if any(h.brace_ports or h.phase_miter_right or joined_rail(h) for h in axes):
            entry["brace_fixed"] = True
        if design.lattice_type.value != "SQUARE":
            continue
        try:
            check_source(design)
            frames = _frames(design, c, axes)
        except ValueError:
            continue
        if frames is None:
            continue
        rot, offset = frames
        xy = np.array([[h.axis_start.x, h.axis_start.y] for h in axes])
        x, y = xy.min(0) - PITCH / 2
        X, Y = xy.max(0) + PITCH / 2
        corners = np.array([[x, y, 0], [X, y, 0], [X, Y, 0], [x, Y, 0]])
        last = len(rot) - 1
        indices = np.unique(np.r_[np.arange(0, last, 4), last])
        sections = corners + indices[:, None, None] * [0, 0, RISE]
        world = sections @ rot[indices].transpose(0, 2, 1) + offset[indices, None, :]
        entry["brace_surface"] = dict(
            stations=indices.tolist(),
            sections=world.tolist(),
            sides=["row-", "column+", "row+", "column-"],
        )
        entry.update(brace_fixed=True, brace_min_bp=24, brace_max_bp=last - 24)


def curved_bonds(design, stock_ids):
    """Measure new paired O3′–P links after applying the authored bend.

    Join checks closure in its tangent frame. Transport the same two marker
    atoms per edge through the ordinary atom transform for the preview report.
    """
    from types import SimpleNamespace
    from backend.core.backbone_continuations import backbone_continuation_edges
    from backend.core.deformation import apply_deformations_to_atoms
    from backend.core.phase_join_fit import paired_sites
    from backend.core.phase_miter import table

    curved = {hid for op in design.deformations for hid in op.affected_helix_ids}
    edges = sorted(
        (a, b)
        for a, b in backbone_continuation_edges(design)
        if (a[0] in stock_ids and b[0] in curved)
        or (a[0] in curved and b[0] in stock_ids)
    )
    if not edges:
        return None
    bank = table()
    axes = {h.id: h for h in design.helices if h.id in curved or h.id in stock_ids}
    tails = paired_sites(axes.values())
    markers = []
    for a, b in edges:
        h = axes[b[0]]
        phosphate = bank.master[
            sum(h.grid_pos) % 2,
            int(b[2] == "REVERSE"),
            b[1] % bank.master.shape[2],
            0,
            0,
        ]
        point = phosphate + [h.axis_start.x, h.axis_start.y, b[1] * RISE]
        for (hid, bp, direction), (x, y, z) in [(a, tails[a][0][8]), (b, point)]:
            markers.append(
                SimpleNamespace(
                    helix_id=hid,
                    bp_index=bp,
                    direction=direction,
                    x=x,
                    y=y,
                    z=z,
                    aux_helix_id="",
                    aux_t=0.0,
                )
            )
    apply_deformations_to_atoms(markers, design)
    xyz = np.array([(a.x, a.y, a.z) for a in markers])
    lengths = np.linalg.norm(xyz[::2] - xyz[1::2], axis=1)
    return dict(
        count=len(edges), min_nm=float(min(lengths)), max_nm=float(max(lengths))
    )
