"""Virtual rigid-link clearance for native distal placement."""

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from backend.core.design_geometry import fitting_geometry
from backend.core.nanoparticle_attachment_fit import attachment_joint
from backend.core.nanoparticle_attachment_obstacles import duplex_obstacles
from backend.core.overhang_root_constraints import root_preserving_rolls
from backend.core.protein import _rotation_between


def pose_clearances(design, anchors, nanoparticle_id, margin=0.05, geometry=None):
    geometry = fitting_geometry(design) if geometry is None else geometry
    particle = next(p for p in design.nanoparticles if p.id == nanoparticle_id)
    initial = particle.pose.to_array()
    owned = {
        r.strand_id for c in design.nanoparticle_conjugations
        if c.nanoparticle_id == nanoparticle_id for r in c.surface_strands
    }
    bound = {a.strand_id for a in anchors}
    targets = {a.overhang_id for a in anchors}
    free = np.asarray(
        [
            n[k]
            for n in geometry
            if n.get("strand_id") in owned - bound
            for k in ("backbone_position", "base_position")
        ]
    ).reshape(-1, 3)
    free_tree = cKDTree((free - initial[:3, 3]) @ initial[:3, :3])
    rows = []
    for a in anchors:
        v = next(
            v for v in design.nanoparticle_connection_versions if v.id == a.version_id
        )
        joint, _ = attachment_joint(design, v, geometry)
        points = np.asarray(
            [
                n[k]
                for n in geometry
                if n.get("strand_id") == a.strand_id
                or n.get("overhang_id") == a.overhang_id
                for k in ("backbone_position", "base_position")
            ]
        )
        static = [
            n
            for n in geometry
            if n.get("strand_id") not in owned
            and (
                n.get("overhang_id") not in targets
                or n.get("overhang_id") == a.overhang_id
            )
        ]
        tree = duplex_obstacles(static, v, a.root)
        rows.append((a, joint, points, tree))

    return PoseClearances(rows, free_tree, particle.diameter_nm, margin)


class PoseClearances:
    """Serializable prepared numerical inputs, with the original arithmetic."""
    def __init__(self, rows, free_tree, diameter_nm, margin):
        self.rows, self.free_tree = rows, free_tree
        self.diameter_nm, self.margin = diameter_nm, margin

    def __call__(self, pose):
        rows, free_tree, margin = self.rows, self.free_tree, self.margin
        clouds, gaps = [], []
        for a, joint, points, tree in rows:
            target = pose[:3, :3] @ a.local_joint + pose[:3, 3]
            ray = target - a.root
            if np.linalg.norm(ray) < 1e-12:
                ray = joint - a.root
            axis = ray / np.linalg.norm(ray)
            swing = _rotation_between(joint - a.root, ray)
            bond = a.export_root_bond
            if bond is not None:
                moving = swing @ (bond.moving - a.root)
                fixed = bond.fixed - a.root
                mp, fp = moving @ axis, fixed @ axis
                mid = moving @ moving + fixed @ fixed - 2 * mp * fp
                amplitude = (
                    2
                    * np.linalg.norm(moving - axis * mp)
                    * np.linalg.norm(fixed - axis * fp)
                )
                gaps.append(amplitude - abs(bond.length_nm**2 - mid))
                rolls = root_preserving_rolls(swing, axis, a.root, bond, [0.0])
                if len(rolls):
                    swing = (
                        Rotation.from_rotvec(axis * min(rolls, key=abs)).as_matrix()
                        @ swing
                    )
            cloud = (points - a.root) @ swing.T + a.root
            clouds.append(cloud)
            gaps.append(
                float(tree.query(cloud)[0].min() - 0.5 - margin) if tree.n else 1.0
            )
            local_cloud = (cloud - pose[:3, 3]) @ pose[:3, :3]
            gaps.append(
                float(free_tree.query(local_cloud)[0].min() - 0.5 - margin)
                if free_tree.n
                else 1.0
            )
            gaps.append(
                float(
                    np.linalg.norm(cloud - pose[:3, 3], axis=1).min()
                    - self.diameter_nm / 2
                    - margin
                )
            )
        for i, cloud in enumerate(clouds):
            for other in clouds[i + 1 :]:
                gaps.append(float(cKDTree(other).query(cloud)[0].min() - 0.5 - margin))
        return np.asarray(gaps)
