"""Articulate independent inter-frame staple inserts with both duplex ports fixed."""

from types import SimpleNamespace
import numpy as np
from scipy.spatial import cKDTree
from backend.core import phase_miter as m, phase_miter_fit as f
from backend.core.topology_integrity import forced_edge

from backend.core.phase_join_insert import chain_seed, rebuild
from backend.core.phase_join_retry import InsertClosureError
from backend.core.phase_join_contacts import InsertScreen, improve, involved


def project(a, b, initial, obstacles, trial=0):
    n = len(initial)
    r = f.library()[0][0]
    radii = np.tile(r, n)
    start = a[8]
    goal = f.virtual(b[None])[0]
    axis = m._unit(goal - start)
    v = m._unit(np.cross(axis, np.eye(3)[np.argmin(abs(axis))]))
    params = np.array(
        [
            (goal + start) * 0.5,
            axis,
            v,
            np.cross(axis, v),
            goal,
            m._unit(b[0] - goal),
            [1.0, 0.0, m.table().cosine],
        ]
    )
    nb = obstacles.reshape(-1, 3)
    ro = np.tile(r, len(obstacles))
    keep = (ro > 0) & (
        np.linalg.norm(nb - params[0], axis=1)
        < 0.5 * np.linalg.norm(goal - start) + 1.85
    )
    obs = np.ascontiguousarray(nb[keep])
    ro = ro[keep]
    # The first two obstacles are the two duplex ports. Exclude covalently
    # adjacent pairs using the same bond graph as the native miter kernel.
    skip = np.zeros((22 * n, 22 * n + len(obs)), np.uint8)
    skip[:, : 22 * n] = f.exclusions((0,) * n)
    for key, atom, adj in [(0, 8, 0), (1, 0, 22 * n - 14)]:
        sel = np.flatnonzero(keep)
        skip[adj, 22 * n + np.flatnonzero(sel // 22 == key)] = 1
        k = np.flatnonzero(sel == 22 * key + atom)
        skip[:, 22 * n + k] = skip[:, adj, None]
    init = np.vstack([initial.reshape(-1, 3), a[7:9]])
    q = np.zeros((n, 6))
    if trial:
        q[:] = np.random.default_rng(813 * trial + 31 * n).normal(
            0, min(1.6, 0.3 * trial), q.shape
        )
    z = np.empty_like(initial, order="C")
    schedule = np.array(
        [
            [2.4, 0.012, 0.70, 1.12, 0.153, 42, 0.001],
            [6, 0.001, 0.72, 1.12, 0.165, 24, 0.0001],
            [1, 0, 0, 0, 0, 40, 1e-10],
        ]
    )
    args = [init, obs, radii, ro, skip, params, schedule]
    if not all(v.flags.c_contiguous for v in args):
        raise ValueError("Miter kernel requires contiguous atom arrays.")
    if f._kernel()(
        n,
        len(obs),
        *[v.ctypes.data for v in args],
        len(schedule),
        q.ctypes.data,
        z.ctypes.data,
    ):
        raise ValueError(f"Native miter kernel cannot fit a {n}-base insert.")
    if not np.isfinite(z).all():
        raise ValueError("Nonfinite residual bridge coordinates.")
    err = max(
        float(np.linalg.norm(z[-1, 8] - goal)),
        abs(float(m._unit(z[-1, 7] - z[-1, 8]) @ params[5] - m.table().cosine)),
    )
    return err, q, z


def _skew_reach(tails, stem, plan, pivot):
    """Bound all skew tail atoms along both bundles, including adjacent lanes."""
    valid = f.library()[0][0] > 0
    points = np.array([xyz[valid] for xyz, _ in tails.values()])
    moving = np.array([hid in stem for hid, _, _ in tails])
    points[~moving] -= plan.hinge
    points[moving] = (
        points[moving] - plan.center - [0, 0, pivot * m.RISE]
    ) @ plan.rotation.T

    # Include the native residue envelope, the ring detector neighborhood
    # and both ends of a bond at the edge of the interval.
    def span(projection):
        return 1 + int(
            np.ceil((np.max(abs(projection)) + m.PITCH + f.SEARCH_NM) / m.RISE)
        )

    return span(points[..., 2]), span(points @ plan.rotation[:, 2])


def surroundings(design, plan, *, include_tails=False):
    """Native contacts in the crossbar frame, including the two already fitted flanks."""
    from backend.core.phase_join import stem_pivot

    bank = m.hc.table() if plan.hex_section else m.table()
    hmap = {h.id: h for h in design.helices}
    stem = set(plan.stem.helix_ids)
    pivot = stem_pivot(plan)
    # Cover the registered interface, including wide stem footprints.
    reach = max(28, plan.setback + 5)
    extra = 0
    if plan.beam.angle != 90 or plan.hex_section is not None:
        reach = max(
            reach, int(np.ceil(plan.beam.radius / (plan.beam.sine * m.RISE))) + 10
        )
        extra = abs(plan.beam.flank(1).stem) + 4
    pts = []
    site = {}
    edges = []
    links = {forced_edge(k) for k in design.forced_ligations}
    # A legal lattice return can shift an insert past the nominal search
    # window. Keep both actual ports even on sparse, rolled sections.
    port_reach = {}
    if plan.beam.angle != 90 or plan.hex_section is not None:
        for pair in links:
            for hid, bp, _ in pair:
                center = pivot if hid in stem else int(round(plan.hinge[2] / m.RISE))
                port_reach[hid] = max(port_reach.get(hid, 0), abs(bp - center))
    tails = m.tail_sites(design)
    root_frames = {}
    if plan.curve:
        # The bent host carries each fitted tail in its native duplex root
        # frame. Include neighboring lanes out to the most distant cut.
        for h in design.helices:
            if h.id in stem:
                continue
            for lane in h.miter_lanes:
                if lane.paired and lane.paired.curved_root:
                    port = lane.paired
                    root_frames[h.id, "FORWARD" if port.step == 1 else "REVERSE"] = (
                        port.root_bp
                    )
        reach = max(
            [reach]
            + [
                abs(k - round(plan.hinge[2] / m.RISE)) + 9
                for h, k, _ in tails
                if h not in stem
            ]
        )
        extra = max([extra] + [abs(k - pivot) + 9 for h, k, _ in tails if h in stem])
    if include_tails:
        if plan.azimuth and tails:
            # The neighboring duplex may continue past its own fitted tail
            # and still meet a laterally displaced tail on another lane.
            host_span, stem_span = _skew_reach(tails, stem, plan, pivot)
            for hid in plan.host.helix_ids + plan.stem.helix_ids:
                span = stem_span if hid in stem else host_span
                port_reach[hid] = max(port_reach.get(hid, 0), span)
        for hid, bp, _ in tails:
            center = pivot if hid in stem else int(round(plan.hinge[2] / m.RISE))
            port_reach[hid] = max(port_reach.get(hid, 0), abs(bp - center) + 6)
    for s in design.strands:
        prev = None
        for dom in s.domains:
            h = hmap[dom.helix_id]
            offset = np.array([h.axis_start.x, h.axis_start.y, 0]) - plan.hinge
            if (
                h.id not in stem
                and not plan.curve
                and h.id not in port_reach
                and abs(offset @ plan.normal) > 2.1 * m.PITCH
            ):
                prev = None
                continue
            rev = int(dom.direction.value == "REVERSE")
            step = 1 - 2 * rev
            center = pivot if h.id in stem else int(round(plan.hinge[2] / m.RISE))
            length = max(17 + extra if h.id in stem else reach, port_reach.get(h.id, 0))
            lo = max(min(dom.start_bp, dom.end_bp), center - length)
            hi = min(max(dom.start_bp, dom.end_bp), center + length)
            if hi < lo:
                prev = None
                continue
            bp = np.arange(lo, hi + 1)[::step]
            q = bank.master[sum(h.grid_pos) % 2, rev, bp % bank.master.shape[2], 0]
            q += np.column_stack(
                (
                    np.full(len(bp), h.axis_start.x),
                    np.full(len(bp), h.axis_start.y),
                    bp * m.RISE,
                )
            )[:, None]
            tags = [(h.id, int(k), dom.direction.value) for k in bp]
            for i, k in enumerate(tags):
                if k in tails:
                    q[i] = tails[k][0]
            if h.id in stem:
                q = (
                    q - plan.center - [0, 0, pivot * m.RISE]
                ) @ plan.rotation.T + plan.hinge
            elif plan.curve:
                stations = [
                    root_frames[k[0], k[2]] if k in tails else k[1] for k in tags
                ]
                q = (
                    q @ plan.curve.rotation[stations].transpose(0, 2, 1)
                    + plan.curve.offset[stations, None]
                )
            start = len(pts)
            pts.extend(q)
            site.update(zip(tags, range(start, len(pts))))
            if prev and tags[0][1] == dom.start_bp and (prev, tags[0]) not in links:
                edges.append((start - 1, start))
            edges.extend(zip(range(start, len(pts) - 1), range(start + 1, len(pts))))
            prev = tags[-1] if tags[-1][1] == dom.end_bp else None
    if plan.hex_section:
        from backend.core.phase_join_phosphate import receivers, turned

        for key, prev in receivers(design.forced_ligations).items():
            pts[site[key]] = turned(pts[site[key]], pts[site[prev]])
    return np.array(pts), site, edges


def solve(design, plan, *, resume=False):
    """Fit the inserts in strand order, then retry only those involved in a contact."""
    pairs = [forced_edge(k) for k in design.forced_ligations]
    x, site, edges = surroundings(design, plan)
    ports = {key: x[site[key]] for pair in pairs for key in pair}
    a, b = (np.stack([ports[e[i]] for e in pairs]) for i in range(2))
    n = np.array([len(k.extra_bases) for k in design.forced_ligations])
    initial = chain_seed(a, f.virtual(b), n)
    y = initial.copy()
    qs = [None] * len(n)
    tree = cKDTree(x[:, 3])

    fixed = []
    for i, (src, dst) in enumerate(pairs):
        center = (a[i, 8] + b[i, 0]) / 2
        near = tree.query_ball_point(
            center, 3.4 + np.linalg.norm(a[i, 8] - b[i, 0]) / 2, return_sorted=True
        )
        fixed.append(
            x[
                [
                    site[src],
                    site[dst],
                    *[j for j in near if j not in (site[src], site[dst])],
                ]
            ]
        )
    mask = np.arange(max(n)) < n[:, None]

    def fit(i, cycle):
        size = n[i]
        mobile = mask.copy()
        mobile[i] = False
        if cycle == 0:
            mobile[i:] = False
        obs = np.concatenate((fixed[i], y[mobile]))
        best = 1e20
        for trial in range(64 if cycle == 0 and plan.extend_closure else 8):
            err, q, z = project(a[i], b[i], initial[i, :size], obs, cycle * 8 + trial)
            if err < best:
                best = err
                bestz = z
                bestq = q
            if err < 1e-8:
                break
        if best >= 1e-8 and qs[i] is None:
            raise InsertClosureError(
                "A staple insert failed chemical closure. Change the attachment or depth."
            )
        if best < 1e-8:
            y[i, :size] = bestz
            qs[i] = bestq

    if resume:
        # Reconstruct the selected solution first. Earlier attempts at
        # different registrations must not influence the obstacle set.
        _, chains = rebuild(design, design.forced_ligations, verify=True)
        for i, link in enumerate(design.forced_ligations):
            y[i, : n[i]] = chains[link.id]
            qs[i] = np.asarray(link.phase_join_steps)
    else:
        for i in range(len(n)):
            fit(i, 0)
    start = len(x)
    owner = np.r_[np.full(start, -1), np.repeat(np.arange(len(n)), n)]
    for (src, dst), size in zip(pairs, n):
        path = [site[src], *range(start, start + size), site[dst]]
        edges.extend(zip(path, path[1:]))
        start += size
    graph = SimpleNamespace(
        mov=owner >= 0,
        owner=owner,
        edges=np.array(edges),
        last=np.array([], int),
        hi=np.array([], int),
    )

    screen = (
        InsertScreen(graph, x)
        if (plan.beam.angle != 90 or plan.hex_section is not None)
        else None
    )

    def defects():
        if screen is not None:
            events = screen.events(y[mask])
            return events, involved(events, graph.owner)
        return f.events(graph, np.concatenate((x, y[mask])), np.zeros(len(owner), int))

    best_score = float("inf")
    # Retain the best closed placement even if contacts remain advisory.
    for cycle in range(24 if resume else 1, 25):
        events, bad = defects()

        score = sum(map(len, events))
        if score < best_score:
            best_score = score
            best_steps = qs.copy()
            best_coords = y.copy()
            best_events = events
        if not bad or cycle == 24:
            break
        for i in sorted(bad):
            fit(i, cycle)

    # Additional oblique retries change a single insert against the best
    # closed neighborhood. Replaying saved steps never enters this search.
    if best_score and screen is not None:
        y[:] = best_coords

        def trial(i, seed):
            mobile = mask.copy()
            mobile[i] = False
            obs = np.concatenate((fixed[i], y[mobile]))
            return project(a[i], b[i], initial[i, : n[i]], obs, seed)

        seeds = range(256, 384) if resume else range(192, 256)
        improve(screen, y, mask, best_steps, best_events, trial, seeds)
    return [q.tolist() for q in best_steps]
