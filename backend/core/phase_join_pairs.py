"""Rank the two strands independently at fixed ports, encode one replayable transfer."""

import ctypes as ct
from functools import lru_cache
from types import SimpleNamespace
import numpy as np
from backend.core.models import MiterTransfer


def _addresses(*arrays):
    if not all(
        a.flags.c_contiguous and a.dtype in (np.int32, np.int64, np.float64)
        for a in arrays
    ):
        raise ValueError("Invalid Join projection buffer.")
    return [a.ctypes.data for a in arrays]


@lru_cache(2)
def _library(engine):
    # The same read-only library and frame convention as Continuous.project.
    native = engine.native

    def bind(name, integers, doubles, buffers, result=None, tail=()):
        fn = getattr(native, "nadoc_join_" + name)
        fn.argtypes = (
            [ct.c_int] * integers
            + [ct.c_double] * doubles
            + [ct.c_void_p] * buffers
            + list(tail)
        )
        fn.restype = result
        return fn

    api = SimpleNamespace(
        features=bind("features", 2, 0, 6),
        scores=bind("scores", 5, 2, 4),
        solos=bind("offset_solos", 7, 3, 12, ct.c_int),
        pairs=bind("pairs", 7, 2, 5, ct.c_int, (ct.c_int,)),
        gaps=bind("gaps", 8, 2, 5, ct.c_int),
        combine=bind("combine", 1, 0, 4),
        rewrite=bind("rewrite", 5, 2, 8, ct.c_double),
    )
    bank = engine.bank.cuts.reshape(-1, 4)
    if bank.dtype != np.int64 or np.any((bank[:, 2:] < 1) | (bank[:, 2:] > 7)):
        raise ValueError("Invalid Join donor lengths.")
    features = np.empty((len(bank), 2, 2, 3))
    api.features(
        len(bank),
        engine.period,
        *_addresses(
            bank, engine.master, engine.body, engine.idx, engine.bank.torsions, features
        ),
    )
    shared = ({}, {})
    for idx, row in enumerate(bank):
        shared[idx % 2].setdefault(tuple(row[2:]), idx)
    return api, features, shared


class PairedLookup:
    def __init__(self, engine, angle, height, parity, reg, limits, *, gap=0.0):
        self.engine = engine
        self.bank = engine.bank.cuts.reshape(-1, 4)
        self.api, self.features, joint = _library(engine)
        self.joint = joint[parity]
        self.p = parity
        self.sizes = self.bank[parity::2, 2:]
        self.reg = reg
        self.lateral_gap = gap
        self.pose = (angle, height)
        self.limits = limits

    def _scores(self, f, h):
        out = np.empty((2, len(self.sizes)))
        self.api.scores(
            out.shape[1],
            self.engine.period,
            self.p,
            f,
            h,
            *self.pose,
            *_addresses(self.reg, self.bank, self.features, out),
        )
        out[self.sizes.T > min(f + h, h + self.limits[2])] = np.inf
        return out

    def _window(self, f, h):
        return (
            f,
            h,
            min(5, self.limits[0] + 2 - f),
            min(5, self.limits[1] + 2 - h),
            *self.pose,
        )

    def _fit(self, role, f, h, ids):
        n = len(ids)
        e = self.engine
        lengths = self.bank[ids, 2 + role]
        q = np.zeros((n, 7, 6))
        trace = np.zeros(n, np.int32)
        radius = np.zeros(n)
        xyz = np.empty((n, 7, 22, 3))
        gap = np.zeros(n)
        window = self._window(f, h)
        self.api.solos(
            n,
            role,
            e.period,
            *window,
            self.lateral_gap,
            *_addresses(
                ids,
                self.bank,
                e.master,
                e.body,
                e.idx,
                e.bank.torsions,
                e.radii,
                self.reg,
                q,
                trace,
                radius,
                xyz,
            ),
        )
        self.api.gaps(
            n,
            e.period,
            self.p,
            role,
            *window,
            *_addresses(self.reg, xyz, lengths, trace, gap),
        )
        return SimpleNamespace(
            ids=ids, n=lengths, q=q, r=radius, xyz=xyz, trace=trace, gap=gap
        )

    def _pair(self, f, h, a, b, compact):
        def pool(t):
            valid = np.flatnonzero(t.trace == 2)
            ranked = valid[np.lexsort((t.r[valid], -t.gap[valid], t.n[valid]))]
            if not compact:
                ranked = ranked[:24]
            return {n: ranked[t.n[ranked] == n][:24] for n in np.unique(t.n[ranked])}

        first, second = pool(a), pool(b)
        lengths = sorted(
            ((s, t) for s in first for t in second if (s, t) in self.joint),
            key=lambda z: (sum(z), z[0]),
        )
        if not lengths:
            return None

        def options(s, t):
            x, y = np.meshgrid(first[s], second[t], indexing="ij")
            return np.column_stack(
                (x.ravel(), y.ravel(), np.full(x.size, s), np.full(x.size, t))
            ).astype(np.int64)

        batches = (
            (options(*v) for v in lengths)
            if compact
            else [np.vstack([options(*v) for v in lengths])]
        )
        for ids in batches:
            u, v, s, t = ids.T
            gap = np.minimum(a.gap[u], b.gap[v])
            self.api.combine(len(ids), *_addresses(a.xyz, b.xyz, ids, gap))
            radius = np.maximum(a.r[u], b.r[v])
            rank = (
                np.lexsort((radius, -gap))
                if compact
                else np.argsort(
                    0.012 * (s + t) + 0.003 * s + 0.02 * radius - np.minimum(gap, 0.16),
                    kind="stable",
                )
            )
            ops = ids[rank]
            flags = np.zeros(len(ops), np.int32)
            self.api.pairs(
                len(ops),
                self.engine.period,
                self.p,
                *self._window(f, h),
                *_addresses(self.reg, a.xyz, b.xyz, ops, flags),
                1,
            )
            hits = np.flatnonzero(flags == 2)
            if len(hits):
                return self._transfer(f, h, (a, b), ops[hits[0]])
        return None

    def _transfer(self, f, h, tails, op):
        """Rebase both fits on a shared length-compatible donor using signed torsions."""
        e = self.engine
        sizes = tuple(op[2:])
        seeds = [int(t.ids[i]) for t, i in zip(tails, op[:2])]
        base = next(
            (s for s in seeds if tuple(self.bank[s, 2:]) == sizes), self.joint[sizes]
        )
        steps = []
        for role, (tail, i) in enumerate(zip(tails, op[:2])):
            n = sizes[role]
            if seeds[role] == base:
                delta = tail.q[i, :n]
            else:
                delta = np.zeros((n, 6))
                error = self.api.rewrite(
                    e.period,
                    base,
                    role,
                    f,
                    h,
                    *self.pose,
                    *_addresses(
                        self.reg,
                        self.bank,
                        e.master,
                        e.body,
                        e.idx,
                        e.bank.torsions,
                        tail.xyz[i],
                        delta,
                    ),
                )
                if not 0 <= error < 1.0e-9:
                    # A failed rebase invalidates this candidate only. The
                    # current clear fit (or coupled fallback) is still usable.
                    return None
            steps.append(delta.tolist())
        return MiterTransfer(
            donor=base, fixed=int(f), moving=int(h), scaffold=steps[0], staple=steps[1]
        )

    def solve(self, f, h, *, compact):
        if min(f, h) < 1 or f > self.limits[0] or h > self.limits[1]:
            return None
        scores = self._scores(f, h)
        ranked = [
            _shortlist(v, self.sizes[:, r], compact) * 2 + self.p
            for r, v in enumerate(scores)
        ]
        if not all(map(len, ranked)):
            return None
        tails = [None, None]
        for k in [max(map(len, ranked))] if compact else [12, 84, 192]:
            for role, choices in enumerate(ranked):
                old = tails[role]
                if (
                    old
                    and (old.trace == 2).sum() >= 6
                    and not np.any(tails[1 - role].trace == 2)
                ):
                    continue
                start = 0 if not old else len(old.ids)
                if start >= len(choices):
                    continue
                batch = self._fit(role, f, h, choices[start:k])
                if old:
                    for attr in vars(batch):
                        setattr(
                            batch,
                            attr,
                            np.concatenate((getattr(old, attr), getattr(batch, attr))),
                        )
                tails[role] = batch
            answer = self._pair(f, h, *tails, compact)
            if answer:
                return answer
        return None


def _shortlist(scores, sizes, compact):
    """Keep length diversity even if the nearest ports all have short donors."""

    def order(values, k):
        k = min(k, len(values))
        ids = np.argpartition(values, k - 1)[:k]
        ids = ids[np.isfinite(values[ids])]
        return ids[np.lexsort((ids, values[ids]))]

    buckets = []
    for size in np.unique(sizes):
        ids = np.flatnonzero(sizes == size)
        buckets.append(ids[order(scores[ids], 64 if compact else 12)])
    if compact:
        return np.concatenate(buckets)
    nearest = order(scores, 192)
    stream = np.concatenate([nearest[:12], *buckets, nearest])
    _, first = np.unique(stream, return_index=True)
    return stream[np.sort(first)[:192]]
