"""Square and honeycomb miters. Reconstruct the two fitted 3′ tails per lane.

All lengths are nm. Coordinates here precede NADOC's cluster and pose passes.
The source table contains native residue frames and joint angles, never a
serialized part, inferred ligation, or a replacement atomistic reference.
"""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from backend.core import phase_miter_honeycomb as hc
from backend.core.constants import HONEYCOMB_COL_PITCH, HONEYCOMB_LATTICE_RADIUS, HONEYCOMB_ROW_PITCH

DIGEST = "6f4db082d1a6607226cd6a391ad420fbd47fc37ad3e45e90979479205ee19e4c"
RISE, PITCH = 0.334, 2.25
ASSIGNMENTS = ("TT", "AT", "TA", "CG", "GC", "mixed")
BASES = "TACG"
# axis endpoints and first moving atom. Negative indices denote the preceding
# C3′ and O3′. The glycosidic rotation acts on the current base alone.
JOINTS = ((-2, -1, 0), (-1, 0, 1), (0, 3, 4), (3, 4, 5), (4, 5, 6), (10, 11, 12))


@lru_cache(maxsize=1)
def table():
    raw = (Path(__file__).with_name("data") / "phase_miter_v1.bin").read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Phase-Aware Miter v1 table failed its integrity check.")
    data = np.frombuffer(raw, "<f8")
    magic, version, length, rise, pitch, cosine = data[:6]
    if (magic, version, length, rise, pitch) != (812631, 1, len(data), RISE, PITCH):
        raise ValueError("Unexpected Phase-Aware Miter table format.")
    offset = 6

    def take(*shape):
        nonlocal offset
        start = offset
        offset += int(np.prod(shape))
        return data[start:offset].reshape(shape)

    return SimpleNamespace(cosine=cosine, master=take(2, 2, 32, 4, 22, 3),
                           body=take(2, 4, 22, 3), counts=take(4).astype(int),
                           cuts=take(960, 8, 2, 4).astype(int),
                           index=take(960, 128, 6).astype(int), torsions=data[offset:])


def grid_index(angle, bp, *, honeycomb=False):
    period, start = (hc.PERIOD, hc.REFERENCE) if honeycomb else (32, 256)
    if angle % 5 or not 5 <= angle <= 150 or not start <= bp < start + period:
        raise ValueError("No exact miter lookup for this angle and plane.")
    return period * (angle // 5 - 1) + bp - start


def codes(assignment, role, bp, row, col):
    if assignment != "mixed":
        return np.where(role, BASES.index(assignment[1]), BASES.index(assignment[0]))
    x = (bp + 17 * row + 43 * col + 1237) * 0x7feb352d
    return ((x ^ (x >> 15)) & 3) ^ role


def _unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def _perpendicular(x, unit_axis):
    return _unit(x - (x * unit_axis).sum(-1, keepdims=True) * unit_axis)


def _frame(x, y):
    z = _unit(np.cross(x, y))
    return np.stack([x, np.cross(z, x), z], -2)


def _rotate(z, origin, axis, theta):
    axis = axis[:, None]
    delta = z - origin[:, None]
    cos = np.cos(theta)[:, None, None]
    z[:] = (origin[:, None] + cos * delta + np.sin(theta)[:, None, None] * np.cross(axis, delta)
            + (1 - cos) * (axis * delta).sum(-1, keepdims=True) * axis)


def _articulate(chain, root, direction, angles):
    """Vectorized over paths. Corrections propagate through downstream residues."""
    for joint, (p, q, start) in enumerate(JOINTS):
        origin = root if p < 0 else chain[:, p]
        axis = -direction if p == -2 else _unit(chain[:, q] - origin)
        _rotate(chain[:, start:22 if joint == 5 else None], origin, axis, angles[:, joint])


@lru_cache(maxsize=8)
def reconstruct(angle, pivot, assignment, *, honeycomb=False):
    return _paths(angle, pivot, assignment, honeycomb=honeycomb)


def _paths(angle, pivot, assignment, lanes=None, sequences=None, offsets=None, *, honeycomb=False, donor_keys=None):
    """Use one kinematic chain for lookup, sequence fitting and recorded replay.

    Adaptive sequences include both ports in chemical traversal order.
    Only the fitting seed is returned in the common, pivot-centred frame.
    """
    if lanes is None:
        lanes = np.arange(128)
    t = hc.table() if honeycomb else table()
    key = grid_index(angle, pivot, honeycomb=honeycomb) if donor_keys is None else donor_keys
    idx = t.index[key, lanes]
    r, c = np.divmod(lanes // 2, 8)
    parity, role = (r + c) % 2, lanes % 2
    di = parity ^ role
    f, m, ns, nt = t.cuts[key, r, parity].T
    n = np.where(role, nt, ns)
    start = np.where(di, pivot + m, pivot - f)
    end = np.where(di, pivot - f, pivot + m)
    ca, sa = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    if donor_keys is None:
        turn = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])  # row vectors
    else:
        # Different depth/phase donors in the same batch.
        turn = np.zeros((len(n), 3, 3))
        turn[:, 0, 0] = 1
        turn[:, 1, 1] = turn[:, 2, 2] = ca
        turn[:, 1, 2], turn[:, 2, 1] = -sa, sa

    adaptive = sequences is not None
    if adaptive:
        letters = np.zeros((len(n), 9), int)
        for i, seq in enumerate(sequences):
            if len(seq) != n[i] + 2:
                raise ValueError("Unexpected miter tail length.")
            letters[i, :len(seq)] = [BASES.index(b) for b in seq]

    x, y = c * PITCH, r * PITCH
    if honeycomb:
        x = c * HONEYCOMB_COL_PITCH
        y = r * HONEYCOMB_ROW_PITCH + parity * HONEYCOMB_LATTICE_RADIUS

    def site(bp, moving, step):
        seq = letters[np.arange(len(n)), step] if adaptive else codes(assignment, role, bp, r, c)
        xyz = t.master[parity, di, bp % t.master.shape[2], seq]
        xyz += np.column_stack((x, y, (bp - pivot) * RISE))[:, None]
        xyz[moving] = xyz[moving] @ (turn if donor_keys is None else turn[moving])
        return xyz

    source = site(start, di == 1, 0)
    root = source[:, 8]
    direction = _unit(source[:, 7] - root)
    p, left, right, o5 = site(end, di == 0, n + 1)[:, :4].transpose(1, 0, 2)
    e = _unit(o5 - p)
    v = _perpendicular(_unit(left - p) + _unit(right - p), e)
    gamma = np.deg2rad(104)
    target = p + 0.1607 * (np.cos(gamma) * e - np.sin(gamma) * v)
    mode = 0 if adaptive else ASSIGNMENTS.index(assignment)
    correction = idx[:, mode] if honeycomb or mode else np.full(len(n), -1)
    chains = np.zeros((len(n), n.max(), 22, 3))
    a, d = root.copy(), direction.copy()
    for j in range(n.max()):
        keep = np.flatnonzero(n > j)
        origin, axis = a[keep], d[keep]
        u = (t.cosine * axis + np.sqrt(1 - t.cosine**2)
             * _perpendicular(target[keep] - origin, axis))
        bp = start + (1 - 2 * di) * (j + 1)
        seq = letters[:, j+1] if adaptive else codes(assignment, role, bp, r, c)
        body = t.body[di[keep], seq[keep]]
        frame = _frame(_unit(body[:, 0]), [1, 0, 0]).transpose(0, 2, 1) @ _frame(u, axis)
        z = origin[:, None] + body @ frame
        # Square stores a fitted seed plus corrections. Honeycomb stores the
        # total rotation applied to the full downstream chain in the next pass.
        if not honeycomb:
            _articulate(z, origin, axis, t.torsions[idx[keep, 0, None] + 6*j + np.arange(6)])
        chains[keep, j] = z
        a[keep], d[keep] = z[:, 8], _unit(z[:, 7] - z[:, 8])

    if adaptive and offsets is None:
        return chains, start, n
    for j in range(n.max()):
        keep = np.flatnonzero(n > j) if adaptive else np.flatnonzero((correction >= 0) & (n > j))
        if not keep.size:
            break
        prev = chains[keep, j - 1]
        origin = prev[:, 8] if j else root[keep]
        axis = _unit(prev[:, 7] - origin) if j else direction[keep]
        z = chains[keep, j:].reshape(len(keep), -1, 3)
        angles = offsets[keep, j] if adaptive else t.torsions[correction[keep, None] + 6*j + np.arange(6)]
        _articulate(z, origin, axis, angles)
        chains[keep, j:] = z.reshape(len(keep), -1, 22, 3)
    residual = np.linalg.norm(chains[np.arange(len(n)), n - 1, 8] - target, axis=1)
    if not np.all(residual < 1e-8):
        raise ValueError("Phase-Aware Miter attachment check failed.")
    # Return to each half's local frame. NADOC applies the live pose once.
    if donor_keys is not None:
        chains[di == 1] = chains[di == 1] @ turn[di == 1, None].swapaxes(-1, -2)
        return chains, start, n  # donor pivot frame
    chains[di == 1] = chains[di == 1] @ turn.T
    chains[..., 2] += pivot * RISE
    chains.setflags(write=False)
    return chains, start, n


def reference_lane(row, column, outside):
    """Map a complete column together, retaining the original checkerboard.

    Only X is periodic. The entire cross-section has one outside support plane.
    Omitting a cell never closes a hole or changes the depth of another row.
    """
    depth = row - outside
    if not 0 <= depth < 8:
        raise ValueError("The calibrated miter covers eight row positions from the outermost axis.")
    return depth, (column + outside) % 8


def reference_bp(bp, *, honeycomb=False):
    return hc.REFERENCE + bp % hc.PERIOD if honeycomb else 256 + bp % 32


@lru_cache(maxsize=16)
def _replay_fits(angle, pivot, records):
    offsets = np.zeros((len(records), 7, 6))
    for i, (_, _, rotations) in enumerate(records):
        offsets[i, :len(rotations)] = rotations
    return _paths(angle, pivot, "adaptive", np.array([r[0] for r in records]),
                  [r[1] for r in records], offsets)


def tail_sites(design):
    sites = {}
    groups = {}
    transfers = {}
    paired = []
    for h in design.helices:
        spec = h.phase_miter
        if spec and (spec.paired or h.brace_ports):
            paired.append(h)
            if spec.paired:
                continue
        if spec and spec.transfer:
            key = spec.angle_deg, spec.position_bp, spec.version == 3, spec.transfer.direction_deg
            transfers.setdefault(key, {})[h.id] = spec
        if spec and spec.fit:
            row, col = divmod(spec.lane, 8)
            role = (row + col) % 2 ^ int(spec.moving)
            records = groups.setdefault((spec.angle_deg, spec.position_bp), {})
            records[h.id] = (2*spec.lane + role, spec.fit.sequence, spec.fit.rotations)
    fitted = {}
    if paired:
        from backend.core.phase_join_fit import paired_sites
        sites.update(paired_sites(paired))
    if transfers:
        from backend.core.phase_miter_replay import replay
        for key, specs in transfers.items():
            fitted.update(replay(*key[:3], specs))
    for (angle, pivot), records in groups.items():
        xyz, start, n = _replay_fits(angle, pivot, tuple(records.values()))
        for i, hid in enumerate(records):
            fitted[hid] = (xyz[i, :n[i]], int(start[i]))
    for helix in design.helices:
        spec = helix.phase_miter
        if spec is None or spec.paired:
            continue
        row, col = divmod(spec.lane, 8)
        di = int(spec.moving)
        role = (row + col) % 2 ^ di
        if spec.fit or spec.transfer:
            chain, root = fitted[helix.id]
        elif spec.version == 2:
            from backend.core.phase_miter_depth import deep_chain
            chain, root = deep_chain(spec.angle_deg, spec.position_bp, row, col, di)
        else:
            lane = 2 * spec.lane + role
            xyz, start, n = reconstruct(spec.angle_deg, spec.position_bp, spec.assignment,
                                        honeycomb=spec.version == 3)
            chain, root = xyz[lane, :n[lane]], int(start[lane])
        dr, dc, db = spec.grid_shift or (0, 0, 0)
        if spec.grid_shift:
            dx, dy = (HONEYCOMB_COL_PITCH, HONEYCOMB_ROW_PITCH) if spec.version == 3 else (PITCH, PITCH)
            chain = chain + [dc * dx, dr * dy, db * RISE]
        for j in range(len(chain)):
            bp = root + (1 - 2 * di) * (j + 1)
            code = (BASES.index(spec.fit.sequence[j+1]) if spec.fit else
                    int(codes(spec.assignment, role, bp, row, col)))
            key = (helix.id, bp + db, "REVERSE" if di else "FORWARD")
            sites[key] = (chain[j], code)
    return sites


def coordinates(site, residue, direction):
    xyz, code = site
    if residue == "D" + BASES[code]:
        return xyz[:table().counts[code]]
    # A later sequence edit keeps the solved sugar and orients the replacement
    # base in the same glycosidic frame. It has no clearance certification.
    di = int(direction == "REVERSE")
    replacement = BASES.index(residue[1])
    body = table().body[di, replacement, :table().counts[replacement]]

    def ring_frame(points):
        return _frame(_unit(points[11] - points[10]), points[12] - points[11])

    ring = (body[11:] - body[10]) @ ring_frame(body).T @ ring_frame(xyz) + xyz[10]
    return np.vstack((xyz[:11], ring))


def world_sites(design, sites, sequence):
    """Transform only the articulated residues via the native atom pose path."""
    from backend.core.deformation import apply_deformations_to_atoms
    markers, spans = [], {}
    for key, site in sites.items():
        hid, bp, direction = key
        base = sequence.get(key, "T").upper()
        xyz = coordinates(site, "D" + (base if base in BASES else "T"), direction)
        spans[key] = slice(len(markers), len(markers) + len(xyz))
        markers.extend(SimpleNamespace(helix_id=hid, bp_index=bp, direction=direction,
                                       x=x, y=y, z=z, aux_helix_id="", aux_t=0.)
                       for x, y, z in xyz)
    apply_deformations_to_atoms(markers, design)
    points = np.array([(a.x, a.y, a.z) for a in markers])
    return {key: points[span] for key, span in spans.items()}


def full_landmarks(xyz):
    """Full display landmarks of one fitted residue in world coordinates."""
    bead = xyz[3]
    ring = xyz[11:]
    center = ring.mean(axis=0)
    tangent = _unit(np.cross(ring[1] - ring[0], ring[2] - ring[0]))
    normal = _perpendicular(center - bead, tangent)
    return bead, center, tangent, normal


def project_full(design, records, *, sites=None, sequence=None):
    """Use the actual O5′ and ring plane in Full, including partial refreshes."""
    from backend.core.atomistic import _build_sequence_map
    from backend.core.native_slab_placement import attach_native_slab_poses

    if sites is None:
        sites = tail_sites(design)
    selected = {(v["helix_id"], v["bp_index"], v["direction"]): v for v in records
                if (v["helix_id"], v["bp_index"], v["direction"]) in sites and not v.get("copy_k")}
    if not selected:
        return
    if sequence is None:
        sequence = _build_sequence_map(design)
    world = world_sites(design, {k: sites[k] for k in selected}, sequence)
    for key, record in selected.items():
        xyz = world[key]
        bead, center, tangent, normal = full_landmarks(xyz)
        record.pop("helical_site", None)
        record.update(placement_source="authored-residue-o5-v1", backbone_position=bead.tolist(),
                      base_position=center.tolist(), axis_tangent=tangent.tolist(), base_normal=normal.tolist())
    attach_native_slab_poses(list(selected.values()))
