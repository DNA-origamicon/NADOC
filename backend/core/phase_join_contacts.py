"""Score residual staple fits with the native atom and ring tests."""

from types import SimpleNamespace

import numpy as np
from scipy.spatial import cKDTree
from backend.core import phase_miter_fit as f


class InsertScreen:
    """Restrict the native detector to sites near the current inserts.

    A ring centre and every intra-base bond midpoint lie inside the ball
    enclosing that base. Inter-base bonds need a separate midpoint query,
    including those spanning two fixed sites. Keep both ports of every
    insert for bond exclusions. Map hit indices back into the original graph.
    """

    def __init__(self, graph, fixed):
        self.graph = graph
        self.fixed = fixed
        self.valid = f.library()[0][0] > 0
        centers, self.radius = self._bounds(fixed)
        self.tree = cKDTree(centers)
        moving = graph.mov[graph.edges].any(1)
        self.inserts = graph.edges[moving]
        self.other = graph.edges[~moving]
        self.midpoints = cKDTree(
            (fixed[self.other[:, 0], 8] + fixed[self.other[:, 1], 0]) * 0.5
        )

    def _bounds(self, sites):
        xyz = sites[:, self.valid]
        centers = xyz.mean(1)
        return centers, np.linalg.norm(xyz - centers[:, None], axis=2).max()

    def events(self, mobile):
        centers, radius = self._bounds(mobile)
        padding = max(f.CL, f.SEARCH_NM) + 1.0e-7
        # Include endpoints of all potentially incident inter-base bonds.
        indices = self.midpoints.query_ball_point(centers, radius + padding)
        keep = np.zeros(len(self.graph.owner), bool)
        keep[self.other[np.concatenate(indices).astype(int)]] = True
        keep[self.inserts] = True
        keep[len(self.fixed) :] = True
        # Mobile inter-base midpoints can project beyond their base balls.
        edge = self.inserts

        def points(index, atom):
            static = index < len(self.fixed)
            pts = np.empty((len(index), 3))
            pts[static] = self.fixed[index[static], atom]
            pts[~static] = mobile[index[~static] - len(self.fixed), atom]
            return pts

        mid = (points(edge[:, 0], 8) + points(edge[:, 1], 0)) * 0.5
        near = self.tree.query_ball_point(
            np.vstack((centers, mid)), radius + self.radius + padding
        )
        keep[np.concatenate(near).astype(int)] = True
        ids = np.flatnonzero(keep)
        remap = np.cumsum(keep) - 1
        edges = self.graph.edges
        local = SimpleNamespace(
            mov=self.graph.mov[ids],
            edges=remap[edges[keep[edges].all(1)]],
            last=self.graph.last,
            hi=self.graph.hi,
        )
        coords = np.concatenate((self.fixed[keep[: len(self.fixed)]], mobile))
        clashes, hits = f.local_events(local, coords, np.zeros(len(ids), int))

        def original(row):
            return [int(ids[i // f.M]) * f.M + i % f.M for i in row]

        return [
            [original(pair) for pair in clashes],
            [[original(b), original(r)] for b, r in hits],
        ]


def _contacts(events):
    clashes, piercings = events
    return {tuple(pair) for pair in clashes} | {
        (tuple(bond), tuple(ring)) for bond, ring in piercings
    }


def involved(events, owner):
    clashes, hits = events
    atoms = [*clashes, *(bond + ring for bond, ring in hits)]
    return {int(owner[i // f.M]) for row in atoms for i in row} - {-1}


def improve(screen, y, mask, steps, events, trial, seeds=range(192, 256)):
    """Accept a closed alternative only when its contacts form a strict subset.

    Use new deterministic torsion seeds after the original 24 x 8 search.
    A rejected trial never becomes an obstacle for the next insert.
    """
    current = _contacts(events)
    pending = involved(events, screen.graph.owner)
    for i in sorted(pending):
        if i not in pending:
            continue
        size = len(steps[i])
        best = y[i, :size].copy()
        for seed in seeds:
            err, q, z = trial(i, seed)
            if not err < 1.0e-8:
                continue
            y[i, :size] = z
            proposed = screen.events(y[mask])
            score = _contacts(proposed)
            if score < current:
                steps[i] = q
                current = score
                best = z
                pending = involved(proposed, screen.graph.owner)
                if i not in pending:
                    break
        y[i, :size] = best


def seam_findings(design, plan):
    """Return contacting lane keys and insert involvement in the settled frame."""
    from backend.core.phase_join_ik import surroundings
    from backend.core.phase_join_insert import rebuild
    from backend.core.topology_integrity import forced_edge

    x, site, edges = surroundings(design, plan, include_tails=True)
    axes = {h.id: h for h in design.helices}
    owner = np.full(len(x), -1)
    keys = []
    for slot, (h, stem, side, layer, _) in enumerate(plan.pairs):
        parity = sum(h.grid_pos) % 2 ^ int(side < 0)
        for hid in (h.id, stem.id):
            lane = next(
                v for v in axes[hid].miter_lanes if v.moving or v.paired.step == side
            )
            step = lane.paired.step
            direction = "FORWARD" if step == 1 else "REVERSE"
            length = len(
                lane.transfer.staple
                if parity ^ int(lane.moving)
                else lane.transfer.scaffold
            )
            for j in range(1, length + 1):
                tag = hid, lane.paired.root_bp + j * step, direction
                owner[site[tag]] = len(keys)
        keys.append(
            (
                (side, slot if plan.azimuth else layer, parity),
                (lane.transfer.fixed, lane.transfer.moving),
            )
        )

    # InsertScreen expects a fixed prefix. Remap both ends of every edge
    # so that covalent exclusions and piercing tests cross the seam.
    order = np.argsort(owner >= 0, kind="stable")
    start = int((owner < 0).sum())
    inverse = np.empty_like(order)
    inverse[order] = np.arange(len(order))
    edges = inverse[np.asarray(edges, dtype=int).reshape(-1, 2)].tolist()
    mobile = [x[order[start:]]]
    end = len(x)
    links = design.forced_ligations
    if links:
        _, inserts = rebuild(design, links)
        for link in links:
            src, dst = forced_edge(link)
            chain = inserts[link.id]
            mobile.append(chain)
            path = [
                inverse[site[src]],
                *range(end, end + len(chain)),
                inverse[site[dst]],
            ]
            edges.extend(zip(path, path[1:]))
            end += len(chain)
    owners = np.r_[owner[order], np.full(end - len(x), len(keys), int)]
    graph = SimpleNamespace(
        mov=owners >= 0,
        owner=owners,
        edges=np.array(edges),
        last=np.array([], int),
        hi=np.array([], int),
    )
    screen = InsertScreen(graph, x[order[:start]])
    events = screen.events(np.concatenate(mobile))
    indices = involved(events, owners)
    return (
        dict(keys[i] for i in indices if i < len(keys)),
        len(keys) in indices,
        sum(map(len, events)),
    )
