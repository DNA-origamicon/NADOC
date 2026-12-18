"""CanDo incremental response about an explicitly assembled reference geometry.

A display bend used to prescribe loop/skips is not by itself a new rest shape.
Revolutes, swept spans, miter cuts and independently posed clusters, however,
cannot be recovered by superposing a single straight lattice on the design.
"""

from collections import Counter

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.backbone_continuations import backbone_continuation_edges
from backend.core.deformation import deformed_nucleotide_arrays
from backend.core.geometry import _frame_from_helix_axis
from backend.core.phase_miter_ports import port_intervals
from backend.core.sequences import domain_bp_range
from backend.core.topology_integrity import forced_edge, slot


def requires_pose(design):
    return (
        any(h.phase_miter for h in design.helices)
        or any(
            op.type == "sweep" or op.id.startswith("revolute_")
            for op in design.deformations
        )
        or any(
            any(c.translation) or any(c.rotation[:3]) for c in design.cluster_transforms
        )
    )


def _connections(design, mesh, lookup, roots):
    """Collapse the two strands of a fitted junction onto its duplex roots."""
    from backend.physics.fem_solver import FEMElement, FEMSpring, KBT, L_P_SS, RISE_SS

    existing = {
        tuple(sorted((e.node_i, e.node_j)))
        for seq in (mesh.elements, mesh.rigid_links, mesh.springs)
        for e in seq
    }
    for a, b in sorted(backbone_continuation_edges(design)):
        i, j = (lookup.get(roots.get(k[:2], k[:2])) for k in (a, b))
        if i is None or j is None or i == j:
            continue
        key = tuple(sorted((i, j)))
        if key in existing:
            continue
        existing.add(key)
        delta = mesh.nodes[j].position - mesh.nodes[i].position
        length = float(np.linalg.norm(delta))
        if length < 1e-9:
            raise ValueError("Coincident CanDo continuation roots")
        mesh.elements.append(
            FEMElement(i, j, length, _frame_from_helix_axis(delta / length))
        )

    # Two inserted strands at one Corner are distinct compliant tethers.
    # Exclude pending ligations and polymer links handled by the base builder.
    realized = {
        (
            slot(a.helix_id, a.end_bp, a.direction),
            slot(b.helix_id, b.start_bp, b.direction),
        )
        for strand in design.strands
        if not strand.is_reference
        for a, b in zip(strand.domains, strand.domains[1:])
    }
    for lig in design.forced_ligations:
        edge = forced_edge(lig)
        if (
            not lig.extra_bases
            or lig.id.startswith("polymer-ligation::")
            or edge not in realized
        ):
            continue
        i, j = (lookup.get(k[:2]) for k in edge)
        if i is None or j is None or i == j or tuple(sorted((i, j))) in existing:
            continue
        contour = len(lig.extra_bases) * RISE_SS
        mesh.springs.append(FEMSpring(i, j, 3 * KBT / (2 * contour * L_P_SS), 0.0))


class PosedReference:
    """One immutable set of world-space sites for mesh, display and thermal frames."""

    def __init__(self, design, mesh, lookup):
        self.anchored = False
        roots = {}
        covered = {
            (dm.helix_id, bp, dm.direction.value)
            for strand in design.strands
            for dm in strand.domains
            if not dm.overhang_id
            for bp in domain_bp_range(dm)
        }
        self.keys = []
        owners, positions, normals, tangents = [], [], [], []
        seen = Counter()
        by_id = {}
        for node in mesh.nodes:
            by_id.setdefault(node.helix_id, []).append(node.global_bp)
        for h in design.helices:
            if h.id not in by_id:
                continue
            arr = deformed_nucleotide_arrays(h, design)
            bps = arr["bp_indices"]
            # First copy defines the node. Deleted sites have no displayed
            # nucleotide, so interpolate the local axis across the deletion.
            samples, first = np.unique(bps, return_index=True)
            if not len(samples):
                raise ValueError(
                    "CanDo requires at least one axis sample per meshed helix"
                )
            active = np.array(by_id[h.id])
            xyz = np.column_stack(
                [np.interp(active, samples, x) for x in arr["axis_points"][first].T]
            )
            for bp, point in zip(active, xyz):
                mesh.nodes[lookup[h.id, bp]].position = point
            for lane, (lo, hi) in zip(h.miter_lanes, port_intervals(h)):
                root = (
                    lane.paired.root_bp if lane.paired else (hi if lane.moving else lo)
                )
                for bp in range(lo, hi + 1):
                    roots[h.id, bp] = (h.id, root)
            keep = []
            for k, (bp, direction) in enumerate(zip(bps, arr["directions"])):
                key = (h.id, int(bp), "REVERSE" if direction else "FORWARD")
                if key not in covered:
                    continue
                self.keys.append((*key, seen[key]))
                seen[key] += 1
                keep.append(k)
                owner = lookup.get(roots.get(key[:2], key[:2]))
                if owner is None:
                    owner = lookup[h.id, active[np.argmin(abs(active - bp))]]
                owners.append(owner)
            positions.append(arr["positions"][keep])
            normals.append(arr["base_normals"][keep])
            tangents.append(arr["axis_tangents"][keep])

        self.owners = np.array(owners, dtype=int)
        self.target = np.vstack(positions)
        self.normals = np.vstack(normals)
        self.tangents = np.vstack(tangents)
        self.axis = np.array([n.position for n in mesh.nodes])
        self.offsets = self.target - self.axis[self.owners]

        # The default gap beam would weld a cut host back across its empty port.
        def across_cut(e):
            a, b = mesh.nodes[e.node_i], mesh.nodes[e.node_j]
            return (
                a.helix_id == b.helix_id
                and b.global_bp > a.global_bp + 1
                and (a.helix_id, a.global_bp + 1) in roots
            )

        mesh.elements = [e for e in mesh.elements if not across_cut(e)]
        from backend.physics.fem_solver import _reframe_elements

        _reframe_elements(mesh, self.axis)
        for link in mesh.rigid_links:
            link.offset = self.axis[link.node_j] - self.axis[link.node_i]
        _connections(design, mesh, lookup, roots)

    def frame(self, u):
        """Apply nodal translations and rotations to original local site offsets."""
        dofs = np.asarray(u).reshape(-1, 6)
        axis = self.axis + dofs[:, :3]
        rotation = Rotation.from_rotvec(dofs[:, 3:]).as_matrix()[self.owners]

        def rotate(v):
            return np.einsum("nij,nj->ni", rotation, v)

        return (
            axis,
            axis[self.owners] + rotate(self.offsets),
            rotate(self.normals),
            rotate(self.tangents),
        )


def default_prestress(design):
    """Register torque is a bundle prediction. Unstapled mechanisms have
    no staple lattice constraining that twist. Offer applied loads first."""
    if not any(h.phase_miter for h in design.helices) and not any(
        op.type == "sweep" or op.id.startswith("revolute_")
        for op in design.deformations
    ):
        return True
    if any(h.loop_skips for h in design.helices):
        return True
    # Only realized staple crossovers count, not brace continuations or nicks.
    from backend.core.topology_integrity import half_slot

    pairs = {
        frozenset((half_slot(x.half_a), half_slot(x.half_b))) for x in design.crossovers
    }
    return any(
        frozenset(
            (
                slot(a.helix_id, a.end_bp, a.direction),
                slot(b.helix_id, b.start_bp, b.direction),
            )
        )
        in pairs
        for strand in design.staples()
        if not strand.is_reference
        for a, b in zip(strand.domains, strand.domains[1:])
        if a.helix_id != b.helix_id
    )


def relative_spring_block(offset, stiffness):
    """Relative displacement at the common midpoint, free of rigid rotation."""
    x, y, z = offset * 0.5
    skew = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    constraint = np.hstack((-np.eye(3), skew, np.eye(3), skew))
    return stiffness * (constraint.T @ constraint)
