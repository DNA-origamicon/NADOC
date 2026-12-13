"""Read native rigid attachment constraints for manual NP motion.

The preview and commit use the same native endpoints. A coarse backbone-bead
contour is not a substitute for a covalent root bond or a saved graft joint.
"""
import numpy as np

from backend.core.nanoparticle_kinematics import _collect_anchors


def motion_constraints(design, nanoparticle_id):
    from backend.core.design_geometry import fitting_geometry
    from backend.core.nanoparticle_attachment_fit import attachment_joint

    geometry = fitting_geometry(design)
    anchors = _collect_anchors(design, nanoparticle_id, geometry=geometry)
    versions = {v.id: v for v in design.nanoparticle_connection_versions
                if v.applied and v.nanoparticle_id == nanoparticle_id}
    if not anchors or len(anchors) != len(versions):
        raise ValueError('Every attached overhang must have resolved movement constraints.')
    return [{
        'overhang_id': a.overhang_id,
        'root_nm': a.root.tolist(),
        'joint_nm': attachment_joint(design, versions[a.version_id], geometry)[0].tolist(),
        'local_joint_nm': a.local_joint.tolist(),
        'radius_nm': a.link_radius,
        'root_bonds': [{'fixed_nm': b.fixed.tolist(), 'moving_nm': b.moving.tolist(),
                        'length_nm': b.length_nm}
                       for b in (a.root_bond, a.export_root_bond) if b is not None],
    } for a in anchors]


def check_motion_constraints(before, after, *, tolerance_nm=3e-6):
    """Check emitted native geometry, including both native root conventions."""
    rows = {r['overhang_id']: r for r in after}
    if rows.keys() != {r['overhang_id'] for r in before}:
        raise ValueError('Movement must preserve every attached overhang.')
    for old in before:
        new = rows[old['overhang_id']]
        errors = [np.linalg.norm(np.asarray(new['root_nm']) - old['root_nm']),
                  abs(new['radius_nm'] - old['radius_nm'])]
        if len(old['root_bonds']) != len(new['root_bonds']):
            raise ValueError('Movement must preserve every covalent root bond.')
        errors.extend(abs(a['length_nm'] - b['length_nm'])
                      for a, b in zip(old['root_bonds'], new['root_bonds']))
        if not np.isfinite(errors).all() or max(errors) > tolerance_nm:
            raise ValueError('This move would stretch an existing attachment. Try a smaller move.')


def check_graft_joints(design, nanoparticle_id, constraints, *, tolerance_nm=3e-6):
    particle = next(p for p in design.nanoparticles if p.id == nanoparticle_id)
    pose = particle.pose.to_array()
    for row in constraints:
        joint = pose[:3, :3] @ np.asarray(row['local_joint_nm']) + pose[:3, 3]
        if np.linalg.norm(joint - row['joint_nm']) > tolerance_nm:
            raise ValueError('This move would separate an attachment from its nanoparticle graft.')
