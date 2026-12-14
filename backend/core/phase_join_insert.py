"""Replay a cross-frame staple from its two native ports and saved dihedrals."""

import numpy as np
from backend.core import phase_miter as m
from backend.core.topology_integrity import forced_edge
from backend.core.phase_miter_fit import virtual


def chain_seed(a, target, counts):
    """Build articulated TT bodies directed toward the virtual O3′ of the acceptor."""
    t = m.table()
    out = np.zeros((len(a), max(counts), 22, 3))
    origin = a[:, 8]
    axis = m._unit(a[:, 7] - origin)
    body = t.body[0, 0]
    basis = m._frame(m._unit(body[0]), [1, 0, 0]).T
    for j in range(max(counts)):
        u = t.cosine * axis + np.sqrt(1 - t.cosine**2) * m._perpendicular(
            target - origin, axis
        )
        z = origin[:, None] + body @ (basis @ m._frame(u, axis))
        out[:, j] = z
        origin = z[:, 8]
        axis = m._unit(z[:, 7] - origin)
    return out


def native_sites(design, links):
    bank = m.hc.table() if design.lattice_type.value == "HONEYCOMB" else m.table()
    axes = {h.id: h for h in design.helices}
    sites = {}

    def native(key):
        hid, bp, direction = key
        h = axes[hid]
        q = bank.master[
            sum(h.grid_pos) % 2,
            int(direction == "REVERSE"),
            bp % bank.master.shape[2],
            0,
        ]
        return q + [
            h.axis_start.x,
            h.axis_start.y,
            h.axis_start.z + (bp - h.bp_start) * m.RISE,
        ]

    for link in links:
        src, dst = forced_edge(link)
        sites[src] = (native(src), 0)
        q = native(dst)
        if link.phase_join_cut:
            from backend.core.phase_join_phosphate import turned

            if design.lattice_type.value != "HONEYCOMB":
                raise ValueError("A rotated through-cut phosphate requires honeycomb.")
            hid, bp, direction = dst
            previous = hid, bp - (1 if direction == "FORWARD" else -1), direction
            q = turned(q, native(previous))
        sites[dst] = (q, 0)
    return m.world_sites(design, sites, {})


def rebuild(design, links, *, verify=False):
    sites = native_sites(design, links)
    a, b = (np.stack([sites[forced_edge(k)[i]] for k in links]) for i in range(2))
    counts = np.array([len(k.extra_bases) for k in links])
    q = np.zeros((len(links), max(counts), 6))
    for i, k in enumerate(links):
        q[i, : counts[i]] = k.phase_join_steps
    # Geometry is evaluated in the current frames. No optimization during replay.
    goal = virtual(b)
    chain = chain_seed(a, goal, counts)
    for j in range(max(counts)):
        i = np.flatnonzero(counts > j)
        prev = chain[i, j - 1] if j else a[i]
        root = prev[:, 8]
        z = chain[i, j:].reshape(len(i), -1, 3)
        m._articulate(z, root, m._unit(prev[:, 7] - root), q[i, j])
        chain[i, j:] = z.reshape(len(i), -1, 22, 3)
    if verify:
        last = chain[np.arange(len(links)), counts - 1]
        cosine = (m._unit(last[:, 7] - last[:, 8]) * m._unit(b[:, 0] - goal)).sum(1)
        if not (
            np.all(np.linalg.norm(last[:, 8] - goal, axis=1) < 1e-8)
            and np.all(abs(cosine - m.table().cosine) < 1e-8)
        ):
            raise ValueError(
                "A residual staple no longer closes at its recorded ports."
            )
    return sites, {link.id: chain[i, : counts[i]] for i, link in enumerate(links)}


def fit(design, plan, rotations=None):
    if rotations is None:
        from backend.core.phase_join_ik import solve

        rotations = solve(design, plan)
    links = design.forced_ligations
    if len(links) != len(rotations):
        raise ValueError("Incomplete residual bridge history.")
    from backend.core.phase_join_phosphate import receivers

    cuts = receivers(links) if plan.hex_section else {}
    links = [
        type(k).model_validate(
            {
                **k.model_dump(),
                "phase_join_steps": q,
                "phase_join_cut": forced_edge(k)[1] in cuts,
            }
        )
        for k, q in zip(links, rotations, strict=True)
    ]
    rebuild(design, links, verify=True)
    return design.model_copy(update=dict(forced_ligations=links))


def atom_sites(design, links):
    from backend.core.atomistic import _native_local_defs, _build_sequence_map

    sites, chains = rebuild(design, links)
    seq = _build_sequence_map(design)

    def atoms(q, base, d):
        residue = "D" + (base if base in m.BASES else "T")
        xyz = m.coordinates((q, 0), residue, d)
        return {
            row[0]: p
            for row, p in zip(_native_local_defs(residue, d), xyz, strict=True)
        }

    sites = {key: atoms(q, seq.get(key, "T"), key[2]) for key, q in sites.items()}
    inserts = {
        (k.id, i): atoms(q, k.extra_bases[i], "FORWARD")
        for k in links
        for i, q in enumerate(chains[k.id])
    }
    return sites, inserts


def project_atoms(design, atoms):
    links = [k for k in design.forced_ligations if k.phase_join_steps]
    if not links:
        return
    sites, inserts = atom_sites(design, links)
    for atom in atoms:
        if atom.copy_k or atom.extension_id:
            continue
        points = (
            inserts.get((atom.crossover_id, atom.extra_base_k))
            if atom.crossover_id
            else sites.get((atom.helix_id, atom.bp_index, atom.direction))
        )
        if points and atom.name in points:
            atom.x, atom.y, atom.z = points[atom.name].tolist()


def project_full(design, records):
    from backend.core.corner_seam_projection import insert_landmarks

    links = [k for k in design.forced_ligations if k.phase_join_steps]
    if not links:
        return
    where = {key: k for k in links for key in forced_edge(k)}
    targets = []
    for record in records:
        key = record["helix_id"], record["bp_index"], record["direction"]
        if (
            key in where
            and not record.get("copy_k")
            and not record.get("is_modification")
        ):
            targets.append((record, key))
    if not targets:
        return
    sites, inserts = atom_sites(design, links)
    landmarks = {}
    for r, key in targets:
        k = where[key]
        r["corner_native_backbone"] = r["backbone_position"]
        r["backbone_position"] = sites[key]["O5'"].tolist()
        r["placement_source"] = "corner-seam-o5-v1"
        if k.id not in landmarks:
            landmarks[k.id] = {
                str(j): insert_landmarks(inserts[k.id, j])
                for j in range(len(k.extra_bases))
            }
        r.setdefault("corner_inserts", {})[k.id] = landmarks[k.id]
