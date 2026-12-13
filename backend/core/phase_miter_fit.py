"""Bounded sequence correction for native square lanes.

The compiled step updates only six torsions per tail residue. The Python
authority independently reconstructs those rotations on replay. Contacts
guide the search, while the attachment residual is a hard constraint.
"""

import ctypes as ct
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile
import threading
import numpy as np
from scipy.spatial import cKDTree

from backend.core.phase_miter import (
    _paths,
    table,
    grid_index,
    PITCH,
    RISE,
    BASES,
    _unit,
)
from backend.core.models import PhaseMiterFit
from backend.core.ring_piercing_scan import scan
from backend.core.ring_piercing import ring_names_for, SEARCH_NM
from backend.core.atomistic_clash_display import DEFAULT_ATOM_CLASH_NM as CL

M = 22  # padded atoms per nucleotide in the native table
_compile_lock = threading.Lock()


@lru_cache(maxsize=1)
def _kernel():
    """Load the optional prebuilt library, or build once in a private directory."""
    path = Path(__file__).with_name("_phase_miter_native.so")
    try:
        if path.exists():
            lib = ct.CDLL(str(path))
        else:
            with tempfile.TemporaryDirectory(prefix="nadoc-miter-") as tmp:
                candidate = Path(tmp) / path.name
                source = Path(__file__).resolve().parents[2] / "native/desktop/phase_miter.cpp"
                subprocess.run(
                    [
                        "c++",
                        "-O3",
                        "-std=c++17",
                        "-fPIC",
                        "-shared",
                        str(source),
                        "-o",
                        str(candidate),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=45,
                )
                lib = ct.CDLL(str(candidate))
        fn = lib.nadoc_miter_optimize
    except (OSError, AttributeError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Sequence correction requires the native miter library or a C++17 compiler."
        ) from exc
    fn.argtypes = [ct.c_int] * 2 + [ct.c_void_p] * 7 + [ct.c_int, ct.c_void_p, ct.c_void_p]
    fn.restype = ct.c_int
    return fn


@lru_cache(maxsize=1)
def library():
    from backend.core.atomistic import (
        _native_local_defs,
        BASE_TEMPLATES,
        _SUGAR_BONDS,
        VDW_RADIUS,
    )

    radii = np.zeros((4, M))
    bonds = []
    rings = []
    for j, base in enumerate(BASES):
        atoms = _native_local_defs("D" + base, "FORWARD")
        names = [a[0] for a in atoms]
        radii[j, : len(atoms)] = [VDW_RADIUS[a[1]] for a in atoms]
        bonds.append(
            np.array(
                [(names.index(i), names.index(k)) for i, k in _SUGAR_BONDS + BASE_TEMPLATES["D" + base][1]],
                int,
            )
        )
        rings.append([(typ, np.array([names.index(i) for i in keys])) for typ, keys in ring_names_for(names)])
    return radii, bonds, rings


def norm(x):
    return np.linalg.norm(x, axis=-1)


def dot(x, y):
    return (x * y).sum(-1)


def virtual(q):
    p, left, right, o5 = np.moveaxis(q[:, :4], 1, 0)
    e = _unit(o5 - p)
    u = _unit(left - p) + _unit(right - p)
    gamma = np.deg2rad(104)
    return p + 0.1607 * (np.cos(gamma) * e - np.sin(gamma) * _unit(u - dot(u, e)[:, None] * e))


class Window:
    """Build only local templates. IDs are residue indices in a temporary array.

    Each path has a donor root, up to seven articulated bases and an acceptor.
    Keep sixteen duplex neighbors on each arm as obstacles, in addition to
    the port itself. The viewport still tests the entire applied design.
    """

    def __init__(self, angle, pivot, cells, sequences):
        self.a = angle
        half = np.deg2rad(angle / 2)
        self.normal = np.array([0, np.sin(half), np.cos(half)])
        self.local = np.array(
            [
                [0, self.normal[1], self.normal[2]],
                [0, self.normal[2], -self.normal[1]],
                [-1, 0, 0],
            ]
        )
        ca, sa = np.cos(2 * half), np.sin(2 * half)
        self.mat = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
        t = table()
        cuts = t.cuts[grid_index(angle, pivot)]
        rows = []
        self.lanes = []
        self.sequences = []
        self.edges = []
        self.lo = []
        self.hi = []
        self.blocks = []
        self.ns = []
        self.identity = []
        for row, col, hid in cells:
            parity = (row + col) % 2
            fixed, moving, *counts = cuts[row, parity]
            for role, n in enumerate(counts):
                lane = len(self.lanes)
                di = parity ^ role
                step = 1 - 2 * di
                start = pivot + moving if di else pivot - fixed
                end = pivot - fixed if di else pivot + moving
                sequence = sequences[hid, role]
                self.lanes.append(16 * row + 2 * (col % 8) + role)
                self.identity.append((hid, bool(di)))
                self.ns.append(n)
                self.sequences.append("".join(sequence[k] for k in [*(start + step * np.arange(n + 1)), end]))
                for donor in (True, False):
                    ix = (
                        np.arange(start - 16 * step, start + (n + 1) * step, step)
                        if donor
                        else np.arange(end, end + 17 * step, step)
                    )
                    ix = [b for b in ix if b in sequence]
                    j = len(rows)
                    if donor:
                        self.lo.append(j + len(ix) - n - 1)
                        self.blocks.append(
                            [
                                *range(self.lo[-1] + 1, self.lo[-1] + n + 1),
                                *([0] * (7 - n)),
                            ]
                        )
                    else:
                        self.hi.append(j)
                    for offset, b in enumerate(ix):
                        owner = lane if donor and offset >= len(ix) - n else -1
                        rows.append(
                            (
                                row,
                                col,
                                b,
                                di,
                                di if donor else 1 - di,
                                BASES.index(sequence[b]),
                                owner,
                            )
                        )
                        if offset:
                            self.edges.append((j + offset - 1, j + offset))
        self.edges = np.array(self.edges)
        self.lanes, self.lo, self.hi, self.ns, self.blocks = map(
            np.asarray, (self.lanes, self.lo, self.hi, self.ns, self.blocks)
        )
        self.last = self.blocks[np.arange(len(self.ns)), self.ns - 1]
        r, c, b, d, m, self.code, self.owner = np.asarray(rows).T
        self.mov = self.owner >= 0
        self.x = t.master[(r + c) % 2, d, b % 32, self.code]
        self.x += np.column_stack((c * PITCH, r * PITCH, (b - pivot) * RISE))[:, None]
        self.x[m == 1] = self.x[m == 1] @ self.mat
        self.x[:, :, 2] += 256 * RISE
        self.origin = np.column_stack(
            [
                c[self.lo] * PITCH,
                r[self.lo] * PITCH,
                256 * RISE - r[self.lo] * PITCH * np.tan(half),
            ]
        )
        z, _, _ = _paths(angle, pivot, "adaptive", self.lanes, self.sequences)
        i, j = np.where(np.arange(7) < self.ns[:, None])
        self.seed = self.x.copy()
        self.seed[self.blocks[i, j]] = (
            z[i, j]
            + np.column_stack(
                [
                    (c[self.lo[i]] // 8) * 8 * PITCH,
                    np.zeros(len(i)),
                    np.full(len(i), 256 * RISE),
                ]
            )[:, None]
        )

    def measure(self, y, code):
        lo = self.lo
        hi = self.hi
        one = np.concatenate([np.r_[i, b[:n]] for i, b, n in zip(lo, self.blocks, self.ns)])
        two = np.concatenate([np.r_[b[:n], i] for i, b, n in zip(hi, self.blocks, self.ns)])
        c3, o3, p, o5 = y[one, 7], y[one, 8], y[two, 0], y[two, 3]

        def ang(i, j, k):
            return np.degrees(np.arccos(np.clip(dot(_unit(i - j), _unit(k - j)), -1, 1)))

        links = np.stack([norm(o3 - p), ang(c3, o3, p), ang(o3, p, o5)], 1)
        error = np.abs(links - [0.1607, 119.7, 104.0])
        start = np.r_[0, np.cumsum(self.ns + 1)[:-1]]
        stop = np.cumsum(self.ns + 1) - 1
        self.links = links
        rad = library()[0][code[self.mov]]
        owner = self.owner[self.mov]
        X, Y, Z = np.moveaxis((y[self.mov] - self.origin[owner, None]) @ self.local.T, -1, 0)
        rho = np.hypot(self.normal[2] * Y - self.normal[1] * abs(X), Z)
        lane = np.zeros(len(self.ns))
        np.maximum.at(lane, owner, np.where(rad > 0, rho + rad, 0).max(1))
        return np.column_stack([links[stop, 0], np.maximum.reduceat(error, start, axis=0), lane])


def local_events(c, x, code):
    # All moving vs all within the retained seam and both crossing directions.
    rad, bb, rings = library()
    valid = rad[code] > 0
    y = x.reshape(-1, 3)
    mob = np.flatnonzero((valid & c.mov[:, None]).ravel())
    pool = np.flatnonzero(valid.ravel())
    pairs = cKDTree(y[mob]).sparse_distance_matrix(cKDTree(y[pool]), CL, output_type="ndarray")
    i, j = mob[pairs["i"]], pool[pairs["j"]]
    good = ((~c.mov[j // M]) | (i < j)) & (pairs["v"] < CL)
    ringlist = []
    edges = []
    for b in range(4):
        offsets = np.flatnonzero(code == b) * M
        edges.append((offsets[:, None, None] + bb[b]).reshape(-1, 2))
        for kind, indices in rings[b]:
            ringlist.extend((0, kind, g) for g in (offsets[:, None] + indices).tolist())
    bonds = np.vstack([*edges, c.edges * M + [8, 0]])
    # Include the projected staple seam in both native detector tests.
    joins = np.column_stack((c.last[1::2] * M + 8, c.hi[1::2] * M))
    bonds = np.vstack((bonds, joins))
    adj = defaultdict(set)
    if good.any():
        for l, r in bonds[np.isin(bonds, np.r_[i[good], j[good]]).any(1)].tolist():
            adj[l].add(r)
            adj[r].add(l)
    close = [
        sorted([l, r])
        for l, r in zip(i[good].tolist(), j[good].tolist())
        if r not in adj[l] and not adj[l] & adj[r]
    ]
    moving = c.mov[bonds // M].any(1)
    fixed = bonds[~moving]
    mobile_rings = [r for r in ringlist if c.mov[r[2][0] // M]]
    centers = np.concatenate(
        [
            y[np.array([r[2] for r in mobile_rings if len(r[2]) == n])].mean(1)
            for n in [5, 6]
            if any(len(r[2]) == n for r in mobile_rings)
        ]
    )
    mid = (y[fixed[:, 0]] + y[fixed[:, 1]]) * 0.5
    fixed = fixed[np.isfinite(cKDTree(centers).query(mid, distance_upper_bound=SEARCH_NM + 1e-7)[0])]
    hit = []
    for e, r in [(bonds[moving], ringlist), (fixed, mobile_rings)]:
        hh = scan(y, e.tolist(), r, max_report=5000, search_nm=SEARCH_NM)
        hit.extend([[t["bond_serials"], t["ring_serials"]] for t in hh])
    return [sorted(close), sorted(hit)]


# Each stage specifies endpoint weight, regularization, contact radius scale,
# lane radius (nm), hard contact distance (nm), iteration limit and damping.
# The final, contact-free stage projects the chain back onto the port constraints.
FAST = np.array(
    [
        [1.4, 0.007, 0.76, 1.110, 0.177, 23, 0.0008],
        [6, 0.0007, 0.71, 1.116, 0.17, 16, 0.0001],
        [1, 0, 0, 0, 0, 16, 1.0e-10],
    ]
)
RETRY = np.array(
    [
        [1.0, 0.002, 0.82, 1.098, 0.183, 40, 0.002],
        [6, 0.0004, 0.65, 1.107, 0.164, 28, 0.0001],
        [1, 0, 0, 0, 0, 24, 1.0e-10],
    ]
)


@lru_cache(maxsize=256)
def exclusions(bases):
    n = len(bases)
    l = M * n
    graph = np.eye(l, dtype=np.uint8)
    for j, b in enumerate(bases):
        a, d = (library()[1][b] + j * M).T
        graph[a, d] = graph[d, a] = 1
        if j:
            graph[j * M, j * M - 14] = graph[j * M - 14, j * M] = 1
    from scipy.sparse import csr_matrix

    g = csr_matrix(graph)
    return ((g @ g @ g).toarray() > 0).astype(np.uint8)


def errors(c, y, code):
    m = c.measure(y, code)
    return (m[:, 1:4].max(1) > 1e-7) | (m[:, 4] > 1.125)


def events(c, y, code):
    rep = local_events(c, y, code)
    who = set()
    for j, items in enumerate(rep):
        for obj in items:
            who.update(c.owner[np.asarray(obj if j == 0 else obj[0] + obj[1]) // M].tolist())
    return rep, who - {-1}


def solve(c, code, x, optimize):
    seed = c.seed
    y = seed.copy()
    Y = virtual(x[c.hi])
    U = _unit(x[c.hi, 0] - Y)
    R = library()[0][code].ravel()
    owner = np.repeat(c.owner, M)
    centers = (x[c.lo, 8] + Y) / 2
    ids = np.flatnonzero((owner < 0) & (R > 0))
    tree = cKDTree(x.reshape(-1, 3)[ids])
    search = norm(Y - x[c.lo, 8]) / 2 + 1.6
    near = tree.query_ball_point(centers, search, return_sorted=True)
    slots = np.flatnonzero((owner >= 0) & (R > 0))
    result = np.zeros((len(c.ns), 7, 6))

    def process(i, trial):
        n = c.ns[i]
        l = n * M
        ix = c.blocks[i, :n]
        a = c.lo[i]
        b = c.hi[i]
        other = slots[owner[slots] != i]
        p = y.reshape(-1, 3)
        other = other[norm(p[other] - centers[i]) < search[i]]
        nb = np.concatenate((ids[near[i]], other))
        skip = np.zeros((l, l + len(nb)), np.uint8)
        skip[:, :l] = exclusions(tuple(code[ix]))
        for base, j, adj in [(a, 8, 0), (b, 0, l - 14)]:
            k = np.flatnonzero((nb // M) == base)
            skip[adj, l + k] = 1
            k = k[nb[k] % M == j]
            skip[:, l + k] = skip[:, adj, None]
        arg = np.vstack(
            [
                c.origin[i],
                c.local,
                Y[i],
                U[i],
                [c.normal[2], c.normal[1], table().cosine],
            ]
        )
        init = np.vstack([seed[ix].reshape(-1, 3), x[a, 7:9]])
        z = np.empty((n, M, 3))
        q = np.zeros((n, 6))
        if trial:
            rng = np.random.default_rng(813 * trial + i)
            q[:] = rng.normal(0, min(1.0, 0.11 * trial), q.shape)
        schedule = FAST if trial == 0 else RETRY
        args = [init, p[nb], library()[0][code[ix]], R[nb], skip, arg, schedule]
        if not all(v.flags.c_contiguous for v in args):
            raise ValueError("Miter kernel requires contiguous atom arrays.")
        if (
            optimize(
                int(n),
                len(nb),
                *[v.ctypes.data for v in args],
                len(schedule),
                q.ctypes.data,
                z.ctypes.data,
            )
            != 0
        ):
            raise ValueError("Invalid miter optimization dimensions.")
        if not np.isfinite(z).all():
            raise ValueError("Invalid miter linkage coordinates.")
        result[i, :n] = q
        y[ix] = z

    for i in range(len(c.ns)):
        process(i, 0)
    # Deterministic restarts address only paths that still miss the port,
    # leave their cylinder or touch a reported contact.
    for t in range(17):
        bad = set(map(int, np.flatnonzero(errors(c, y, code))))
        if not bad or t % 3 == 0:
            ev, incident = events(c, y, code)
            bad |= incident
        if not bad:
            break
        for i in sorted(bad):
            process(i, t + 1)
    return y, result, bad


def retry(c, x, code, y, q, optimize):
    seed = c.seed
    Y = virtual(x[c.hi])
    U = _unit(x[c.hi, 0] - Y)
    R = library()[0][code].ravel()
    owner = np.repeat(c.owner, M)
    centers = (x[c.lo, 8] + Y) / 2
    search = norm(Y - x[c.lo, 8]) / 2 + 1.6
    slots = np.flatnonzero((owner >= 0) & (R > 0))
    fixed = np.flatnonzero((owner < 0) & (R > 0))
    nearby = cKDTree(x.reshape(-1, 3)[fixed]).query_ball_point(centers, search, return_sorted=True)
    yflat = y.reshape(-1, 3)

    def fix(i, cycle):
        n = c.ns[i]
        l = n * M
        ix = c.blocks[i, :n]
        a = c.lo[i]
        b = c.hi[i]
        other = slots[owner[slots] != i]
        other = other[norm(yflat[other] - centers[i]) < search[i]]
        nb = np.concatenate((fixed[nearby[i]], other))
        skip = np.zeros((l, l + len(nb)), np.uint8)
        skip[:, :l] = exclusions(tuple(code[ix]))
        for base, j, adj in [(a, 8, 0), (b, 0, l - 14)]:
            k = np.flatnonzero((nb // M) == base)
            skip[adj, l + k] = 1
            k = k[nb[k] % M == j]
            skip[:, l + k] = skip[:, adj, None]
        param = np.vstack(
            [
                c.origin[i],
                c.local,
                Y[i],
                U[i],
                [c.normal[2], c.normal[1], table().cosine],
            ]
        )
        init = np.vstack([seed[ix].reshape(-1, 3), x[a, 7:9]])
        z = np.empty((n, M, 3))
        raw = library()[0][code[ix]]
        r = raw.ravel()
        args = [init, yflat[nb], raw, R[nb], skip, param]
        if not all(v.flags.c_contiguous for v in args):
            raise ValueError("Miter kernel requires contiguous atom arrays.")
        ptr = [v.ctypes.data for v in args]
        best = None
        rng = np.random.default_rng(2461 + cycle * 47 + i)

        for h in range(15 if cycle < 3 else 35):
            v = np.zeros((n, 6))
            if h in [0, 2]:
                v[:] = q[i, :n]
            elif h >= 3:
                v[:] = rng.normal(0, [0.08, 0.25, 0.6, 1.25][h % 4], v.shape)
            # Competing contacts can hold the wall open. Use a continuation to release near contacts.
            t = (cycle + h) % 4
            s = [0.61, 0.49, 0.52, 0.42][t]
            sched = np.array(
                [
                    [1.4, 0.001, 0.65, 1.107, 0.166, 50, 0.001],
                    [4.0, 0.0001, s, 1.119, 0.14, 40, 0.00004],
                    [12.0, 0.00001, s, 1.1238, 0.127, 35, 0.00001],
                    [1.0, 0, 0, 0, 0, 25, 1.0e-10],
                ]
            )
            if (
                optimize(
                    int(n),
                    len(nb),
                    *ptr,
                    sched.ctypes.data,
                    len(sched),
                    v.ctypes.data,
                    z.ctypes.data,
                )
                != 0
            ):
                raise ValueError("Invalid miter optimization dimensions.")
            if not np.isfinite(z).all():
                raise ValueError("Invalid miter linkage coordinates.")
            Z = z.reshape(-1, 3)
            X, D, B = ((Z - c.origin[i]) @ c.local.T).T
            wall = np.where(r > 0, np.hypot(c.normal[2] * D - c.normal[1] * abs(X), B) + r, 0).max()
            err = max(
                norm(z[-1, 8] - Y[i]),
                abs(_unit(z[-1, 7] - z[-1, 8]) @ U[i] - table().cosine),
            )
            io = np.flatnonzero(r > 0)
            from scipy.spatial.distance import cdist

            dist = cdist(Z[io], np.vstack((Z, args[1])))
            dist[(skip[io] > 0)] = 99
            dist[:, :l][:, r == 0] = 99
            closest = dist.min()
            score = (
                max(0, err - 1e-10),
                max(0, 0.085 - closest),
                max(0, wall - 1.125),
                max(0, 0.159 - closest),
                max(0, wall - 1.115),
            )
            if best is None or score < best[0]:
                best = (score, v.copy(), z.copy(), h)
            if not any(score[:3]) and closest > [0.15, 0.13, 0.126, 0.111][min(3, cycle)]:
                break
        q[i, :n] = best[1]
        y[ix] = best[2]

    for t in range(9):
        ev, incident = events(c, y, code)
        bad = sorted(set(map(int, np.flatnonzero(errors(c, y, code)))) | incident)
        if not bad or t == 8:
            break
        for i in bad:
            fix(i, t)
    return y


def fit_window(angle, pivot, cells, sequences):
    with _compile_lock:
        optimize = _kernel()
    c = Window(angle, pivot, cells, sequences)
    y, q, bad = solve(c, c.code, c.x, optimize)
    if bad:
        y = retry(c, c.x, c.code, y, q, optimize)
    measurements = c.measure(y, c.code)
    if not np.all(measurements[:, 1:4] < 1.0e-7):
        raise ValueError("The sequence fit could not close its attachments. Try another plane.")
    contacts = local_events(c, y, c.code)
    fits = {}
    for i, (hid, moving) in enumerate(c.identity):
        fit = PhaseMiterFit(sequence=c.sequences[i], rotations=q[i, : c.ns[i]].tolist())
        fits.setdefault(hid, [None, None])[int(moving)] = fit.model_dump(mode="json")
    return fits, [len(group) for group in contacts]
