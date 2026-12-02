"""Shared automatic NP placement: distal roots first, bundle surface gap second.

This is a bounded geometric authoring search, not a physical relaxation or a
proof of the global optimum. It changes only rigid poses and preserves roots.
"""
import numpy as np
from scipy.spatial import cKDTree

from backend.core.design_geometry import fitting_geometry
from backend.core.nanoparticle import replace_gold_nanosphere
from backend.core.nanoparticle_kinematics import _collect_anchors, _swing_duplexes
from backend.core.nanoparticle_attachment_obstacles import protein_points, particle_clearance
from backend.core.nanoparticle_distal_clearance import pose_clearances
from backend.core.nanoparticle_distal_solver import distal_poses


def place_distal(design, nanoparticle_id, *, fixed_center=False, pending_connections=(), starts=12,
                 checked_geometry=None):
    particle = next(p for p in design.nanoparticles if p.id == nanoparticle_id)
    geometry = fitting_geometry(design)
    anchors = _collect_anchors(design, nanoparticle_id, geometry=geometry)
    expected = sum(v.applied and v.nanoparticle_id == nanoparticle_id
                   for v in design.nanoparticle_connection_versions)
    if not anchors or len(anchors) != expected:
        raise ValueError('Every applied nanoparticle connection must have a resolved anchor.')
    ignored_oh = {p['overhang_id'] for p in pending_connections}
    ignored_strands = {p['strand_id'] for p in pending_connections}
    geometry = [n for n in geometry
                if n.get('overhang_id') not in ignored_oh and n.get('strand_id') not in ignored_strands]
    owned = {r.strand_id for c in design.nanoparticle_conjugations
             if c.nanoparticle_id == nanoparticle_id for r in c.surface_strands}
    targets = {a.overhang_id for a in anchors}
    static = [n for n in geometry if n.get('strand_id') not in owned
              and n.get('overhang_id') not in targets]
    points = np.asarray([n[k] for n in static for k in ('backbone_position','base_position')]).reshape(-1,3)
    tree = cKDTree(points)
    radius = particle.diameter_nm / 2
    proteins = protein_points(design, geometry)
    protein_tree = cKDTree(proteins)
    others = [p for p in design.nanoparticles if p.id != nanoparticle_id]
    molecular = pose_clearances(design, anchors, nanoparticle_id, geometry=geometry)

    def bundle_gap(pose):
        return float(tree.query(pose[:3,3])[0] - radius - 0.25) if tree.n else 0.0

    def constraints(pose):
        center = pose[:3,3]
        gaps = [bundle_gap(pose)] if tree.n else []
        if protein_tree.n:
            gaps.append(float(protein_tree.query(center)[0] - radius - 0.2))
        gaps.extend(np.linalg.norm(center-p.pose.to_array()[:3,3])-radius-p.diameter_nm/2 for p in others)
        return np.r_[gaps, molecular(pose)]

    initial = particle.pose.to_array()
    proposals = distal_poses(initial, [a.local_joint for a in anchors], [a.root for a in anchors],
        [a.link_radius for a in anchors], starts=starts, pose_constraints=constraints,
        bundle_clearance=bundle_gap if tree.n else None, fixed_center=fixed_center)
    for proposal in proposals:
        pose = proposal['pose']
        try:
            moved = replace_gold_nanosphere(design, nanoparticle_id, pose=pose.reshape(-1).tolist())
            moved, ids = _swing_duplexes(moved, nanoparticle_id, anchors, pose)
            actual = [n for n in fitting_geometry(moved)
                      if n.get('overhang_id') not in ignored_oh and n.get('strand_id') not in ignored_strands]
            if len(ids) != len(anchors) or particle_clearance(moved, actual, nanoparticle_id) < -1e-6:
                continue
            # Recheck the emitted poses, including native free-corona phase policy.
            final_anchors = _collect_anchors(moved, nanoparticle_id, geometry=actual)
            if np.min(pose_clearances(moved, final_anchors, nanoparticle_id, margin=0.0, geometry=actual)(pose)) < -1e-6:
                continue
            if checked_geometry is not None:
                # Invocation-local, exact emitted design only. Never persisted or
                # reused after another edit; callers still perform their checks.
                checked_geometry.update(design=moved, nucleotides=actual,
                                        anchors={a.overhang_id: a for a in final_anchors})
            return moved, {k:v for k,v in proposal.items() if k != 'pose'} | {
                'placement_method':'distal-bundle-clearance-v1', 'anchor_count':len(anchors)}
        except ValueError:
            continue
    raise ValueError('No collision-free distal placement preserves all nanoparticle attachments. Adjust the anchors or graft sites.')


def prepare_distal_application(design, version_id):
    """Restore conflicting carriers, then locate free joints at the current NP pose.

    Saved duplex topology contains the carrier pose at the original application.
    It is not a current world-space graft position after the sphere has moved.
    This preparation belongs only to new numerical application commands.
    """
    from backend.core.nanoparticle_connections import set_version_applied
    target = next(v for v in design.nanoparticle_connection_versions if v.id == version_id)
    out = design
    for version in design.nanoparticle_connection_versions:
        if ((version.id == target.id or version.strand_id == target.strand_id
             or version.overhang_id == target.overhang_id)
                and (version.applied or version.duplex_id is not None)):
            out = set_version_applied(out, version.id, False)
    particle = next(p for p in out.nanoparticles if p.id == target.nanoparticle_id)
    return replace_gold_nanosphere(out, particle.id, pose=particle.pose.values)
