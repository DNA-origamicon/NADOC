// Independent Join tail fits on the continuous miter kernel. Include after its primitives.
#pragma once
static void arms(Trial &t, int p, int period, Pose pose, int fixed, int moving, const V *reg) {
    for (int role = 0; role < 2; role++)
        for (int s = 0; s < 2; s++)
            for (int k = 0; k < W; k++) {
                int bp = s ? moving + k : -fixed - k;
                const V *v =
                    reg +
                    (((4 * s + 2 * p + (role ^ p)) * period + (bp % period + period) % period) * B);
                for (int z = 0; z < B; z++)
                    t.arm[role][s][k][z] = pose.put(v[z], bp, s);
            }
}
extern "C" int nadoc_join_offset_solos(int n, int role, int period, int fixed, int moving, int wf, int wm,
                                double angle, double height, double lateral, const int64_t *ids, const int64_t *cuts,
                                const V *master, const V *body, const int64_t *idx,
                                const double *torsions, const double *radii, const V *reg, double *q,
                                int *trace, double *rad, V *out) {
    const double a = angle * pi_rad / 180.;
    Pose pose = {cos(a / 2), sin(a / 2), cos(a), sin(a), height * tan(a / 2) / .334, lateral};
    int lengths[] = {wf, wm};
    Trial t;
    int par = ids[0] % 2, d = role ^ par;
    arms(t, par, period, pose, fixed, moving, reg);
    for (int j = 0; j < n; j++) {
        int ix = ids[j];
        auto dc = cuts + 4 * ix;
        auto base = [&](int bp) {
            return master + ((par * 2 + d) * period + (bp % period + period) % period) * B;
        };
        Fit f;
        f.init(dc[role + 2], t.arm[role][d][0], t.arm[role][1 - d][0], radii);
        V v[Max];
        Library{period, cuts, idx, master, body, torsions}.path(ix, role, v);
        Frame old(base((ix / 16) % period + (d ? 1 : -1) * dc[d])), now(t.arm[role][d][0]);
        for (int z = 0; z < f.l; z++)
            f.seed[z] = f.root + now.mul(old.back(v[z]));
        if (!f.run(pose))
            continue;
        rad[j] = f.radius;
        memcpy(q + 6 * N * j, f.q, sizeof(double) * f.k);
        memcpy(out + Max * j, f.x, sizeof(V) * f.l);
        Res rr[4 * W + N];
        int k = 0;
        for (int r = 0; r < 2; r++) {
            int dir = r ^ par;
            for (int i = lengths[dir] - 1; i >= 0; i--)
                rr[k++].init(t.arm[r][dir][i], i ? t.arm[r][dir][i - 1] : (r == role ? f.x : nullptr),
                             i ? dir : -1);
            if (r == role)
                for (int i = 0; i < f.n; i++)
                    rr[k++].init(f.x + i * B, i + 1 < f.n ? f.x + (i + 1) * B : t.arm[r][1 - dir][0],
                                 -1);
            for (int i = 0; i < lengths[1 - dir]; i++)
                rr[k++].init(t.arm[r][1 - dir][i],
                             i + 1 < lengths[1 - dir] ? t.arm[r][1 - dir][i + 1] : nullptr, 1 - dir);
        }
        trace[j] = conflict(rr, k) ? 1 : 2;
    }
    return 0;
}
extern "C" int nadoc_join_pairs(int n, int period, int par, int fixed, int moving, int wf, int wm,
                                double angle, double height, const V *reg, const V *sc, const V *st,
                                const int64_t *options, int *trace, int limit) {
    const double a = angle * pi_rad / 180.;
    Pose pose = {cos(a / 2), sin(a / 2), cos(a), sin(a), height * tan(a / 2) / .334};
    int lengths[] = {wf, wm};
    Trial t;
    arms(t, par, period, pose, fixed, moving, reg);
    for (int j = 0; j < n; j++) {
        for (int r = 0; r < 2; r++) {
            t.fit[r].n = options[4 * j + r + 2];
            memcpy(t.fit[r].x, (r ? st : sc) + Max * options[4 * j + r], B * t.fit[r].n * sizeof(V));
        }
        Res rr[4 * W + 2 * N];
        int k = 0;
        for (int r = 0; r < 2; r++) {
            int dir = r ^ par;
            auto &f = t.fit[r];
            for (int i = lengths[dir] - 1; i >= 0; i--)
                rr[k++].init(t.arm[r][dir][i], i ? t.arm[r][dir][i - 1] : f.x, i ? dir : -1);
            for (int i = 0; i < f.n; i++)
                rr[k++].init(f.x + i * B, i + 1 < f.n ? f.x + (i + 1) * B : t.arm[r][1 - dir][0], -1);
            for (int i = 0; i < lengths[1 - dir]; i++)
                rr[k++].init(t.arm[r][1 - dir][i],
                             i + 1 < lengths[1 - dir] ? t.arm[r][1 - dir][i + 1] : nullptr, 1 - dir);
        }
        trace[j] = conflict(rr, k) ? 1 : 2;
        if (trace[j] == 2 && !--limit)
            break;
    }
    return 0;
}
// Minimum nonbonded separation of a single tail against its two arms and itself.
// Apply the same 1- and 2-bond graph exclusions as the independent full scan.
extern "C" int nadoc_join_gaps(int n, int period, int par, int role, int fixed, int moving, int wf,
                               int wm, double angle, double height, const V *reg, const V *all,
                               const int64_t *sizes, const int *trace, double *dist) {
    double a = angle * pi_rad / 180.;
    Pose pose = {cos(a / 2), sin(a / 2), cos(a), sin(a), height * tan(a / 2) / .334};
    Trial t;
    arms(t, par, period, pose, fixed, moving, reg);
    int d = role ^ par, lengths[] = {wf, wm};
    bool adj[20][20] = {}, skip[20][20] = {};
    for (auto &edge : link)
        adj[edge[0]][edge[1]] = adj[edge[1]][edge[0]] = true;
    for (int i = 0; i < 20; i++)
        for (int j = 0; j < 20; j++) {
            skip[i][j] = adj[i][j] || i == j;
            for (int k = 0; k < 20; k++)
                skip[i][j] |= adj[i][k] && adj[k][j];
        }
    for (int z = 0; z < n; z++) {
        if (trace[z] != 2)
            continue;
        const V *x = all + Max * z;
        int l = sizes[z];
        double best = 100;
        auto diff = [&](const V *u, const V *v, int edge) {
            for (int i = 0; i < 20; i++)
                for (int j = 0; j < 20; j++) {
                    if (edge == 1 && ((i == 8 && (j == 0 || adj[j][0])) || (j == 0 && adj[i][8])))
                        continue;
                    if (edge == 2 && skip[i][j])
                        continue;
                    best = min(best, (u[i] - v[j]).sq());
                }
        };
        for (int b = 0; b < l; b++) {
            const V *y = x + B * b;
            for (int i = 0; i <= b; i++)
                diff(x + B * i, y, b == i ? 2 : b == i + 1);
            for (int r = 0; r < 2; r++)
                for (int s = 0; s < 2; s++)
                    for (int k = 0; k < lengths[s]; k++) {
                        if (s == d)
                            diff(t.arm[r][s][k], y, role == r && k == 0 && b == 0);
                        else
                            diff(y, t.arm[r][s][k], role == r && k == 0 && b == l - 1);
                    }
        }
        dist[z] = sqrt(best);
    }
    return 0;
}
extern "C" void nadoc_join_combine(int n, const V *sc, const V *st, const int64_t *ops, double *score) {
    for (int j = 0; j < n; j++) {
        const V *x = sc + ops[4 * j] * Max, *y = st + ops[4 * j + 1] * Max;
        double bound = score[j] * score[j];
        for (int i = 0; i < ops[4 * j + 2] * B; i++)
            if (i % B < 20)
                for (int k = 0; k < ops[4 * j + 3] * B; k++)
                    if (k % B < 20)
                        bound = min(bound, (x[i] - y[k]).sq());
        score[j] = sqrt(bound);
    }
}
// End displacement and C3' direction in the donor O3' frame.
extern "C" void nadoc_join_features(int n, int period, const int64_t *cuts, const V *master,
                                    const V *body, const int64_t *idx, const double *torsions,
                                    V *result) {
    Library lib{period, cuts, idx, master, body, torsions};
    for (int k = 0; k < n; k++)
        for (int role = 0; role < 2; role++) {
            int parity = k % 2, d = parity ^ role;
            auto c = cuts + 4 * k;
            int bp = (k / 16) % period + (d ? 1 : -1) * c[d];
            Frame src(master + ((parity * 2 + d) * period + (bp % period + period) % period) * B);
            V bytes[Max];
            lib.path(k, role, bytes);
            V *end = bytes + (c[role + 2] - 1) * B;
            result[4 * k + 2 * role] = src.back(end[8]);
            result[4 * k + 2 * role + 1] = src.back((end[7] - end[8]).unit());
        }
}
extern "C" void nadoc_join_scores(int n, int period, int parity, int f, int h, double angle,
                                  double height, const V *reg, const int64_t *cuts, const V *features,
                                  double *values) {
    const double a = angle * pi_rad / 180.;
    Pose pose = {cos(a / 2), sin(a / 2), cos(a), sin(a), height * tan(a / 2) / .334};
    Trial t;
    arms(t, parity, period, pose, f, h, reg);
    for (int r = 0; r < 2; r++) {
        int d = r ^ parity;
        auto q = t.arm[r][d][0];
        auto end = t.arm[r][1 - d][0];
        Frame frame(q);
        V y = target(end), u = frame.back((end[0] - y).unit()), x = frame.back(y - q[8]);
        for (int j = 0; j < n; j++) {
            int ix = 2 * j + parity;
            const V *v = features + 4 * ix + 2 * r;
            double residual = (v[0] - x).sq();
            double ang = v[1].dot(u) + .4954586684324076;
            values[r * n + j] = residual + .35 * .35 * ang * ang + .012 * cuts[ix * 4 + 2 + r];
        }
    }
}
// Convert a fitted chain into a single length-compatible record in its actual port frame.
extern "C" double nadoc_join_rewrite(int period, int base, int role, int fixed, int moving, double angle,
                                     double height, const V *reg, const int64_t *cuts, const V *master,
                                     const V *body, const int64_t *idx, const double *torsions,
                                     const V *dest, double *out) {
    const double a = angle * pi_rad / 180.;
    Pose pose = {cos(a / 2), sin(a / 2), cos(a), sin(a), height * tan(a / 2) / .334};
    Trial t;
    int par = base % 2, d = par ^ role;
    arms(t, par, period, pose, fixed, moving, reg);
    const V *src = t.arm[role][d][0];
    const auto dc = cuts + base * 4;
    int n = dc[role + 2], bp = (base / 16) % period + (d ? 1 : -1) * dc[d];
    Frame old(master + ((par * 2 + d) * period + (bp % period + period) % period) * B), now(src);
    V v[Max];
    Library{period, cuts, idx, master, body, torsions}.path(base, role, v);
    for (int i = 0; i < B * n; i++)
        v[i] = src[8] + now.mul(old.back(v[i]));
    constexpr int first[] = {0, 1, 4, 5, 6, 12};
    for (int i = 0; i < n; i++) {
        auto prev = i ? v + (i - 1) * B : src;
        auto row = v + i * B;
        for (int j = 0; j < 6; j++) {
            int off = first[j];
            V p = j == 0 ? prev[7] : j == 1 ? prev[8] : row[j == 2 ? 0 : off - 2];
            V ax = ((j == 0 ? prev[8] : row[off - 1]) - p).unit();
            V x = row[off] - p, y = dest[i * B + off] - p;
            double q = atan2(ax.dot(x.cross(y)), x.dot(y) - ax.dot(x) * ax.dot(y));
            double b = cos(q), s = sin(q);
            out[6 * i + j] = q;
            for (int l = off; l < (j == 5 ? B : (n - i) * B); l++) {
                V w = row[l] - p;
                row[l] = p + w * b + ax.cross(w) * s + ax * (ax.dot(w) * (1 - b));
            }
        }
    }
    double err = 0;
    for (int i = 0; i < n * B; i++)
        if (i % B < 20)
            err = max(err, (v[i] - dest[i]).sq());
    return sqrt(err);
}

// Both buffers are in increasing native bp order, [bp, direction, atom].
// Report the end of each forbidden interval in the direction of the
// surviving arm. A nick removes a bond when either endpoint is trimmed.
extern "C" int nadoc_join_contacts(int n, int m, int host_sign, int stem_sign, const V *host,
                                   const V *stem, const uint8_t *links, int *pairs) {
    int count = 0;
    auto site = [](Res &a, const V *x, int i, int d, int size, int group, bool outgoing) {
        int j = i + (d ? -1 : 1);
        auto at = [&](int k) { return x + (k * 2 + d) * B; };
        a.init(at(i), outgoing && j >= 0 && j < size && isfinite(at(j)->x) ? at(j) : nullptr, group);
    };
    for (int i = 0; i < n; ++i)
        for (int j = 0; j < m; ++j) {
            if (abs(host[i * 2 * B].z - stem[j * 2 * B].z) > 3.)
                continue;
            for (int u = 0; u < 2; ++u)
                for (int v = 0; v < 2; ++v) {
                    if (!isfinite(stem[(j * 2 + v) * B].x))
                        continue;
                    Res rr[2];
                    site(rr[0], host, i, u, n, 0, links[2 * i + u]);
                    site(rr[1], stem, j, v, m, 1, true);
                    if (!conflict(rr, 2))
                        continue;
                    int a = i, b = j;
                    const auto h = rr[0].next, s = rr[1].next;
                    if (h) {
                        Res test[2];
                        site(test[0], host, i, u, n, 0, false);
                        test[1] = rr[1];
                        if (!conflict(test, 2))
                            a += min(0, host_sign * (u ? -1 : 1)) * host_sign;
                    }
                    if (s) {
                        Res test[2];
                        site(test[1], stem, j, v, m, 1, false);
                        test[0] = rr[0];
                        if (!conflict(test, 2))
                            b += min(0, stem_sign * (v ? -1 : 1)) * stem_sign;
                    }
                    pairs[count * 2] = a;
                    pairs[count * 2 + 1] = b;
                    ++count;
                }
        }
    return count;
}
