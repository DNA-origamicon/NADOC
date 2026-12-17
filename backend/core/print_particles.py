"""Tessellate isolated bare particles without allocating the intervening volume."""

from functools import lru_cache

import numpy as np

from backend.core.surface import SurfaceMesh


@lru_cache(maxsize=8)
def _sphere(steps):
    """Latitude rings with shared pole vertices, outward winding and exact axis extrema."""
    cols = 2 * steps
    phi = np.arange(1, steps)[:, None] * np.pi / steps
    theta = np.arange(cols) * np.pi / steps
    rings = np.stack(
        (
            np.sin(phi) * np.cos(theta),
            np.sin(phi) * np.sin(theta),
            np.broadcast_to(np.cos(phi), (steps - 1, cols)),
        ),
        axis=-1,
    )
    vertices = np.vstack(([0, 0, 1], rings.reshape(-1, 3), [0, 0, -1]))
    a = np.arange(1, len(vertices) - 1).reshape(-1, cols)
    b = np.roll(a, -1, axis=1)
    top = np.stack((np.zeros(cols, int), a[0], b[0]), axis=1)
    bottom = np.stack((np.full(cols, len(vertices) - 1), b[-1], a[-1]), axis=1)
    sides = np.stack((a[:-1], a[1:], b[1:], a[:-1], b[1:], b[:-1]), axis=-1)
    return vertices, np.vstack((top, sides.reshape(-1, 3), bottom))


def isolated_particles(scene, spacing, probe):
    """Return a direct mesh only when closing cannot join any two particle bodies."""
    if scene.positions or not scene.cores:
        return None
    centers = np.array([c for c, _ in scene.cores])
    radii = np.array([r for _, r in scene.cores])
    for i, (center, radius) in enumerate(scene.cores):
        gaps = np.linalg.norm(centers[:i] - center, axis=1) - radii[:i] - radius
        if np.any(gaps <= 2 * (probe + spacing)):
            return None
    vertices, faces = [], []
    offset = 0
    for center, radius in scene.cores:
        # Even ring count includes the equator. Bound the chord error by
        # a fraction of a voxel rather than tessellating the solid interior.
        steps = max(32, 2 * int(np.ceil(np.pi * np.sqrt(radius / spacing))))
        v, f = _sphere(steps)
        vertices.append(center + radius * v)
        faces.append(f + offset)
        offset += len(v)
    return SurfaceMesh(
        np.concatenate(vertices).astype(np.float32),
        np.concatenate(faces).astype(np.int32),
        [],
    )


def conjugation_paths(design, model, xyz, transform):
    """World-space print centerlines. Never infer bonds from spatial proximity."""
    from backend.core.nanoparticle_atomistic import LINKER_ATOM_NAMES

    particles = {p.id: p for p in design.nanoparticles if p.visible}
    grafts = {
        record.strand_id: (particles[c.nanoparticle_id], c, record)
        for c in design.nanoparticle_conjugations
        if c.nanoparticle_id in particles
        for record in c.surface_strands
    }
    biotin = {r.strand_id for p in particles.values() for r in p.biotin_dna}
    if not (grafts or biotin):
        return None

    linker = set()
    sulfur = {}
    terminal = {}
    for i, atom in enumerate(model.atoms):
        sid = atom.strand_id
        if sid in biotin and atom.residue == "BTE":
            linker.add(i)
        if sid not in grafts:
            continue
        if atom.is_modified and atom.name in LINKER_ATOM_NAMES:
            linker.add(i)
            if atom.name == "SNP":
                sulfur[sid] = i
        five = grafts[sid][1].attach_end == "5p"
        if atom.name == ("O5'" if five else "O3'"):
            rank = atom.seq_num if five else -atom.seq_num
            if sid not in terminal or rank < terminal[sid][0]:
                terminal[sid] = rank, i

    # Include the bond into the terminal DNA oxygen/phosphate. A failed
    # biotin fit has no such bond and must stay unconnected.
    edges = [(i, j) for i, j in model.bonds if i in linker or j in linker]
    paths = list(xyz[edges]) if edges else []
    for sid, (particle, conjugation, record) in grafts.items():
        world = transform @ particle.pose.to_array()
        anchor = world[:3, 3] + world[:3, :3] @ np.asarray(record.site_local) * (
            particle.diameter_nm / 2
        )
        if sid in sulfur:
            paths.append([anchor, xyz[sulfur[sid]]])
        elif sid in terminal:
            # Display-only spacers have a recorded graft but no heavy atoms.
            # Support only that explicit attachment, without inventing chemistry.
            paths.append([anchor, xyz[terminal[sid][1]]])
    return np.asarray(paths) if paths else None
