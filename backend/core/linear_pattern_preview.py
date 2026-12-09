"""Display-only solids for an evaluated linear pattern; never author geometry."""
import numpy as np

from backend.core.constants import BDNA_RISE_PER_BP, HELIX_RADIUS
from backend.core.protein import compose_protein_world_transform, resolve_overhang_anchor


def pattern_preview_solids(source, result, geometry):
    before = {s.id: s for s in source.strands}
    old_sites = {(s.id, d.helix_id, bp, d.direction.value)
                 for s in source.strands for d in s.domains
                 for bp in range(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp) + 1)}
    changed = {s.id for s in result.strands if before.get(s.id) != s}
    axes = {}
    for n in geometry:
        if n.get('strand_id') not in changed:
            continue
        if (n.get('strand_id'), n['helix_id'], n['bp_index'], n['direction']) in old_sites:
            continue
        # Native helical sites carry the posed axis, including bends and rotations.
        center = n.get('helical_site', {}).get('axis_point')
        if center is None:
            center = n['backbone_position']  # non-helical tails follow their realized path
        axes.setdefault(n['helix_id'], {})[n['bp_index']] = (np.asarray(center), np.asarray(n['axis_tangent']))
    cylinders = []
    for sites in axes.values():
        runs = []
        for bp in sorted(sites):
            if not runs or bp != runs[-1][-1] + 1:
                runs.append([])
            runs[-1].append(bp)
        for run in runs:
            points = [sites[bp][0] for bp in run]
            points.insert(0, points[0] - sites[run[0]][1] * BDNA_RISE_PER_BP / 2)
            points.append(points[-1] + sites[run[-1]][1] * BDNA_RISE_PER_BP / 2)
            # Merge straight runs; retain segments wherever the posed axis bends.
            simplified = [points[0]]
            for i in range(1, len(points) - 1):
                a, b = points[i] - simplified[-1], points[i + 1] - points[i]
                if np.dot(a, b) <= 0 or np.linalg.norm(np.cross(a, b)) > 1e-7:
                    simplified.append(points[i])
            simplified.append(points[-1])
            cylinders.extend(dict(start=a.tolist(), end=b.tolist(), radius=HELIX_RADIUS)
                             for a, b in zip(simplified, simplified[1:]) if np.linalg.norm(b-a) > 1e-8)
    ellipsoids = []
    old_particles = {p.id for p in source.nanoparticles}
    for p in result.nanoparticles:
        if p.id not in old_particles:
            ellipsoids.append(dict(kind='nanoparticle', center=[0, 0, 0], radii=[p.diameter_nm / 2]*3,
                                   transform=p.pose.to_array().tolist()))
    assets = {a.id: a for a in result.protein_assets}
    old_proteins = {p.id for p in source.protein_attachments}
    for p in result.protein_attachments:
        if p.id in old_proteins:
            continue
        asset = assets[p.asset_id]
        if not asset.atoms:
            continue
        tip, outward = resolve_overhang_anchor(geometry, p.target.overhang_id, p.target.attach_end) if p.target.kind == 'overhang' else (None, None)
        world = compose_protein_world_transform(asset, p, tip, outward)
        xyz = np.array([[a.x, a.y, a.z] for a in asset.atoms])
        low, high = xyz.min(axis=0), xyz.max(axis=0)
        # Same atom bounds and 0.18 nm padding as proteinOvoidSpec.
        ellipsoids.append(dict(kind='protein', center=((low+high)/2).tolist(),
                               radii=((high-low)/2 + .18).tolist(), transform=world.tolist()))
    return dict(cylinders=cylinders, ellipsoids=ellipsoids)
