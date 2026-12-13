"""Shared automatic NP placement: first valid rigid sphere/capsule configuration.

This is bounded geometric feasibility, not a physical relaxation or a
maximal-distance/clearance optimization. It changes only rigid poses and preserves roots.
"""
import numpy as np

from backend.core.design_geometry import fitting_geometry
from backend.core.nanoparticle import replace_gold_nanosphere
from backend.core.nanoparticle_kinematics import _collect_anchors, _swing_duplexes
from backend.core.nanoparticle_attachment_obstacles import protein_points, particle_clearance
from backend.core.nanoparticle_distal_clearance import pose_clearances
from backend.core.nanoparticle_distal_solver import distal_poses
from backend.core.nanoparticle_attachment_fit import attachment_joint


def _problem(design, nanoparticle_id, pending_connections):
    particle = next(p for p in design.nanoparticles if p.id == nanoparticle_id)
    from backend.core.nanoparticle_attachment_preparation import prepared_geometry
    prepared = prepared_geometry(design, nanoparticle_id)
    geometry = native_geometry = (prepared[1] if prepared is not None else fitting_geometry(design))
    anchors = _collect_anchors(design, nanoparticle_id, geometry=geometry)
    expected = sum(v.applied and v.nanoparticle_id == nanoparticle_id
                   for v in design.nanoparticle_connection_versions)
    if not anchors or len(anchors) != expected:
        raise ValueError('Every applied nanoparticle connection must have a resolved anchor.')
    ignored_oh = {p['overhang_id'] for p in pending_connections}
    ignored_strands = {p['strand_id'] for p in pending_connections}
    geometry = [n for n in geometry
                if n.get('overhang_id') not in ignored_oh and n.get('strand_id') not in ignored_strands]
    proteins = protein_points(design, geometry)
    versions = {v.id: v for v in design.nanoparticle_connection_versions}
    joints = [(a, attachment_joint(design, versions[a.version_id], geometry)[0]) for a in anchors]

    from backend.core.nanoparticle_primitive_placement import PrimitiveClearances
    constraints = PrimitiveClearances(design, particle, anchors, geometry, joints, proteins,
                                     prepared=(prepared[0], prepared[2]) if prepared is not None else None)
    constraints.joints = joints
    constraints.capsules = constraints.static + constraints.others + constraints.proteins
    constraints.geometry = native_geometry
    return particle.pose.to_array(), anchors, constraints, None



class DistalClearances:
    def __init__(self, tree, radius, protein_tree, other_centers, other_radii, molecular):
        self.tree, self.radius, self.protein_tree = tree, radius, protein_tree
        self.other_centers, self.other_radii, self.molecular = other_centers, other_radii, molecular

    def bundle_gap(self, pose):
        tree, radius = self.tree, self.radius
        return float(tree.query(pose[:3,3])[0] - radius - 0.25) if tree.n else 0.0

    def __call__(self, pose):
        tree, radius, protein_tree = self.tree, self.radius, self.protein_tree
        other_centers, other_radii, molecular = self.other_centers, self.other_radii, self.molecular
        center = pose[:3,3]
        gaps = [self.bundle_gap(pose)] if tree.n else []
        if protein_tree.n:
            gaps.append(float(protein_tree.query(center)[0] - radius - 0.2))
        gaps.extend(np.linalg.norm(center-other_centers, axis=1)-radius-other_radii)
        return np.r_[gaps, molecular(pose)]


def solve_distal_chunk(initial, local_joints, roots, lengths, constraints, bundle_gap, starts, indices):
    return distal_poses(initial, local_joints, roots, lengths, starts=starts, pose_constraints=constraints,
        bundle_clearance=bundle_gap, _seed_indices=indices)


def place_distal(design, nanoparticle_id, *, fixed_center=False, pending_connections=(), starts=12,
                 checked_geometry=None):
    initial, anchors, constraints, bundle_gap = _problem(design, nanoparticle_id, pending_connections)
    def candidates():
        from backend.core.nanoparticle_feasible_solver import feasible_poses
        # Cheap analytic candidates first; every candidate still passes the
        # primitive and emitted-native checks below. Keep ranked starts and the
        # complete bounded fallback if these few candidates cannot be accepted.
        if not fixed_center:
            if len(anchors) == 1:
                from itertools import islice
                from backend.core.nanoparticle_capsule_placement import iter_proposals
                for item in islice(iter_proposals(initial, anchors[0], constraints.joints[0][1],
                                                 constraints.capsules, constraints.radius), 4):
                    if np.min(constraints(item['pose'])) >= -1e-6:
                        yield {**item, 'placement_method': 'capsule-cheap-first-v1',
                               'max_link_error_nm': 0., 'optimizer_success': True}
            else:
                yield from feasible_poses(initial, [a.local_joint for a in anchors],
                    [a.root for a in anchors], [a.link_radius for a in anchors],
                    constraints=constraints, bands=constraints.bands, starts=1)
        from backend.core.nanoparticle_algebraic_start import algebraic_starts
        seeds = ([] if fixed_center else algebraic_starts(
            initial, anchors, constraints.joints, constraints.capsules, constraints.radius))
        if len(anchors) == 1 and not fixed_center:
            for pose in seeds:
                # Coarse envelopes guide directions but can overlap even when
                # the fine native-derived envelopes are clear.
                if np.min(constraints(pose)) >= -1e-6:
                    yield {'pose': pose, 'placement_method': 'capsule-algebraic-start-v1',
                           'max_link_error_nm': 0., 'optimizer_success': True}
        yield from feasible_poses(initial, [a.local_joint for a in anchors],
            [a.root for a in anchors], [a.link_radius for a in anchors],
            constraints=constraints, bands=constraints.bands, seed_poses=seeds,
            prefer_seeds=True,
            fixed_center=fixed_center, starts=min(starts, 8))
    ignored_oh = {p['overhang_id'] for p in pending_connections}
    ignored_strands = {p['strand_id'] for p in pending_connections}
    for proposal in candidates():
        pose = proposal['pose']
        try:
            moved = replace_gold_nanosphere(design, nanoparticle_id, pose=pose.reshape(-1).tolist())
            checked_roots = {}
            moved, ids = _swing_duplexes(moved, nanoparticle_id, anchors, pose,
                                       checked_roots=checked_roots)
            from backend.core.nanoparticle_geometry_reuse import refresh_attachment_geometry
            actual = [n for n in refresh_attachment_geometry(design, moved, constraints.geometry)
                      if n.get('overhang_id') not in ignored_oh and n.get('strand_id') not in ignored_strands]
            clearance = particle_clearance(moved, actual, nanoparticle_id)
            if len(ids) != len(anchors) or clearance < -1e-6:
                continue
            # Recheck the emitted poses, including native free-corona phase policy.
            final_anchors = _collect_anchors(moved, nanoparticle_id, geometry=actual,
                                             checked_roots=checked_roots)
            if np.min(pose_clearances(moved, final_anchors, nanoparticle_id, margin=0.0, geometry=actual)(pose)) < -1e-6:
                continue
            if checked_geometry is not None:
                # Invocation-local, exact emitted design only. Never persisted or
                # reused after another edit; callers still perform their checks.
                checked_geometry.update(design=moved, nucleotides=actual,
                                        anchors={a.overhang_id: a for a in final_anchors},
                                        clearance_nm=clearance)
            return moved, {k:v for k,v in proposal.items() if k != 'pose'} | {
                'placement_method':proposal.get('placement_method', 'distal-bundle-clearance-v1'), 'anchor_count':len(anchors)}
        except ValueError:
            continue
    raise ValueError('No collision-free placement was found within the bounded attachment solve. Adjust the anchors or graft sites.')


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
