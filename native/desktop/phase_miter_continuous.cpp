// Phase-aware placement on native unassigned T frames. Coordinates are in nm.
// One joint update propagates through all downstream residues except base rotation.
#include "phase_miter_vector.hpp"
#include <algorithm>
#include <cstdint>
#include <cstring>
using namespace std;
constexpr double pi_rad = 3.14159265358979323846;
constexpr int B = 22, N = 7, Max = B * N;
struct Frame {
    V u, v, w;
    V mul(V p) const { return u * p.x + v * p.y + w * p.z; }
    V back(V p) const { return {p.dot(u), p.dot(v), p.dot(w)}; }
    Frame(const V *donor) {
        u = (donor[7] - donor[8]).unit();
        w = u.cross(donor[5] - donor[8]).unit();
        v = w.cross(u);
    }
};
struct Pose {
    double c, s, C, S, u;
    double lateral = 0; // signed separation of the stem axis from the host axis (nm)
    V turn(V p) const { return {p.x, C * p.y + S * p.z, C * p.z - S * p.y}; }
    V put(V v, int b, int side) const {
        v.z += (b + (side ? -u : u)) * .334;
        return side ? turn(v) : v;
    }
};
// Re-evaluate one paired donor from the original production arrays. Angles are radians.
static inline V target(const V *end) {
    V e = (end[3] - end[0]).unit();
    V w = (end[1] - end[0]).unit() + (end[2] - end[0]).unit();
    V v = (w - e * w.dot(e)).unit();
    return end[0] + (e * cos(104 * pi_rad / 180) - v * sin(104 * pi_rad / 180)) * .1607;
}
static inline void joints(V *points, int n, V prev, V root, const double *angles) {
    static constexpr int first[] = {0, 1, 4, 5, 6, 12};
    for (int j = 0; j < 6; j++) {
        int a = first[j] - 2, b = first[j] - 1;
        if (j == 2)
            a = 0;
        V p = j == 0 ? prev : j == 1 ? root : points[a];
        V axis = ((j == 0 ? root : points[b]) - p).unit();
        double c = cos(angles[j]), s = sin(angles[j]);
        for (int l = first[j]; l < (j == 5 ? B : n * B); l++) {
            V w = points[l] - p;
            points[l] = p + w * c + axis.cross(w) * s + axis * (axis.dot(w) * (1 - c));
        }
    }
}
struct Library {
    int period;
    const int64_t *orig, *idx;
    const V *master, *body;
    const double *torsion;
    void path(int ix, int role, V *out) const {
        bool hc = period == 21;
        int key = ix / 16, r = ix / 2 % 8, p = ix % 2, off = key % period, d = p ^ role;
        auto c = orig + 4 * ix;
        const V *b = body + B * d;
        int lane = r * 16 + ((p + r) % 2) * 2 + role;
        auto q = torsion + idx[key * 128 + lane];
        int n = c[role + 2];
        double a = (key / period + 1) * (5 * pi_rad / 180) * (d ? -1 : 1);
        double y = hc ? 3.375 * r + p * 1.125 : 2.25 * r;
        double u = y * tan(abs(a) / 2) / .334;
        Pose pos = {cos(a / 2), sin(a / 2), cos(a), sin(a), u};
        auto base = [&](int arm) {
            int bp = off + (arm ? 1 : -1) * c[arm];
            return master + B * ((p * 2 + d) * period + (bp % period + period) % period);
        };
        V from = base(d)[8];
        from.z += (d ? 1 : -1) * (c[d] - u) * .334;
        V to = target(base(1 - d));
        to.z += (d ? -1 : 1) * (c[1 - d] - u) * .334;
        V Y = pos.turn(to) - from;
        V prev = base(d)[7] - base(d)[8], root = {0, 0, 0};
        V h = b[0].unit(), w = h.cross({1, 0, 0}).unit(), v = w.cross(h);
        double cosb = -.4954586684324076, sinb = sqrt(1 - cosb * cosb);
        for (int j = 0; j < n; j++) {
            V axis = (prev - root).unit(), del = Y - root;
            V x = axis * cosb + (del - axis * axis.dot(del)).unit() * sinb;
            V z = x.cross(axis).unit(), t = z.cross(x);
            V *chain = out + j * B;
            for (int i = 0; i < B; i++)
                chain[i] = root + x * b[i].dot(h) + t * b[i].dot(v) + z * b[i].dot(w);
            if (!hc)
                joints(chain, 1, prev, root, q + 6 * j);
            root = chain[8];
            prev = chain[7];
        }
        if (hc)
            for (int j = 0; j < n; j++)
                joints(out + j * B, n - j, j ? out[(j - 1) * B + 7] : base(d)[7] - base(d)[8],
                       j ? out[(j - 1) * B + 8] : V{}, q + 6 * j);
    }
};

struct Fit {
    int n, l, k;
    V seed[Max], x[Max], p[42], v[42], root, prev, Y, U;
    const double *r;
    int lo[42], hi[42];
    double q[42], radius, error;
    double R[24][42], rhs[24];
    int rows;
    void init(int count, const V *donor, const V *accept, const double *radii) {
        n = count;
        l = n * B;
        k = 6 * n;
        root = donor[8];
        prev = donor[7];
        r = radii;
        V e = (accept[3] - accept[0]).unit(),
          b = (accept[1] - accept[0]).unit() + (accept[2] - accept[0]).unit();
        V a = (b - e * e.dot(b)).unit();
        Y = accept[0] + (e * cos(104 * pi_rad / 180) - a * sin(104 * pi_rad / 180)) * .1607;
        U = (accept[0] - Y).unit();
        for (int j = 0; j < k; j++) {
            static constexpr int starts[] = {0, 1, 4, 5, 6, 12};
            lo[j] = j / 6 * B + starts[j % 6];
            hi[j] = j % 6 == 5 ? j / 6 * B + B : l;
            q[j] = 0;
        }
    }
    void rotate() {
        memcpy(x, seed, l * sizeof(V));
        for (int j = 0; j < k; j++) {
            int b = j / 6 * B, h = j % 6;
            static constexpr int from[] = {-15, -14, 0, 3, 4, 10}, to[] = {-14, 0, 3, 4, 5, 11};
            int a = b + from[h], d = b + to[h];
            p[j] = a < 0 ? (a == -15 ? prev : root) : x[a];
            v[j] = ((d < 0 ? root : x[d]) - p[j]).unit();
            if (q[j] == 0)
                continue;
            double co = cos(q[j]), si = sin(q[j]);
            for (int z = lo[j]; z < hi[j]; z++) {
                V w = x[z] - p[j];
                x[z] = p[j] + w * co + v[j].cross(w) * si + v[j] * (v[j].dot(w) * (1 - co));
            }
        }
    }
    void jac(int idx, V g, double offset) {
        rhs[rows] = offset;
        for (int j = 0; j < k; j++)
            R[rows][j] = (idx >= lo[j] && idx < hi[j]) ? g.dot(v[j].cross(x[idx] - p[j])) : 0;
        rows++;
    }
    bool evaluate(Pose a, double wall) {
        rotate();
        rows = 0;
        int last = l - 14;
        V e = x[last] - Y, t = (x[last - 1] - x[last]).unit();
        double h = t.dot(U) + .4954586684324076;
        error = max(sqrt(e.sq()), abs(h));
        jac(last, {1, 0, 0}, -e.x);
        jac(last, {0, 1, 0}, -e.y);
        jac(last, {0, 0, 1}, -e.z);
        rhs[rows] = -.35 * h;
        for (int j = 0; j < k; j++)
            R[rows][j] = j % 6 == 5 ? 0 : .35 * U.dot(v[j].cross(t));
        rows++;
        radius = 0;
        for (int j = 0; j < l; j++) {
            double rad = r[j % B];
            if (rad == 0)
                continue;
            V pt = x[j];
            double z = pt.y * a.s + pt.z * a.c;
            V dy = z > 0 ? V{0, a.C, -a.S} : V{0, 1, 0};
            // The two half-cylinders have different centerlines on a skew Join.
            if (z > 0)
                pt.x -= a.lateral;
            double d = pt.dot(dy), rho = sqrt(d * d + pt.x * pt.x);
            radius = max(radius, rho + rad);
            if (rho + rad > wall && rows < 24)
                jac(j, (dy * d + V{pt.x, 0, 0}) * (1 / rho), wall - .0006 - rho - rad);
        }
        return error < 5.e-12 && radius < 1.12499999;
    }
    // Minimum-norm update with only four endpoint constraints plus active wall constraints.
    bool run(Pose a) {
        double H[24][24], y[24], dq[42];
        for (int it = 0; it < 16; it++) {
            if (evaluate(a, 1.12496))
                return true;
            if (it == 15)
                return false;
            for (int i = 0; i < rows; i++) {
                double z = rhs[i];
                for (int j = 0; j <= i; j++) {
                    double s = 0;
                    for (int k0 = 0; k0 < k; k0++)
                        s += R[i][k0] * R[j][k0];
                    for (int u = 0; u < j; u++)
                        s -= H[i][u] * H[j][u];
                    if (i == j)
                        H[i][j] = sqrt(max(s + (i < 4 ? 1.e-10 : 1.e-5), 1.e-14));
                    else {
                        H[i][j] = s / H[j][j];
                        z -= H[i][j] * y[j];
                    }
                }
                y[i] = z / H[i][i];
            }
            for (int i = rows - 1; i >= 0; i--) {
                for (int j = i + 1; j < rows; j++)
                    y[i] -= H[j][i] * y[j];
                y[i] /= H[i][i];
            }
            double peak = .45;
            for (int j = 0; j < k; j++) {
                dq[j] = 0;
                for (int u = 0; u < rows; u++)
                    dq[j] += R[u][j] * y[u];
                peak = max(peak, abs(dq[j]));
            }
            if (it >= 7 && (peak > 1.5 || error > .15 || radius > 1.25))
                return false;
            for (int j = 0; j < k; j++)
                q[j] += dq[j] * (.45 / peak);
        }
        return false;
    }
};
constexpr int link[21][2] = {{0, 1},   {0, 2},   {0, 3},   {3, 4},   {4, 5},   {5, 6},   {5, 7},
                             {6, 10},  {7, 8},   {7, 9},   {9, 10},  {10, 11}, {11, 12}, {12, 14},
                             {14, 15}, {15, 17}, {17, 18}, {18, 11}, {12, 13}, {15, 16}, {17, 19}};
constexpr int rid[2][6] = {{10, 9, 7, 5, 6, 0}, {11, 12, 14, 15, 17, 18}};
struct BB {
    V lo{1e6, 1e6, 1e6}, hi{-1e6, -1e6, -1e6};
    void push(V a) {
        lo = {min(a.x, lo.x), min(a.y, lo.y), min(a.z, lo.z)};
        hi = {max(a.x, hi.x), max(a.y, hi.y), max(a.z, hi.z)};
    }
    bool next(const BB &b, double r) const {
        return lo.x <= b.hi.x + r && b.lo.x <= hi.x + r && lo.y <= b.hi.y + r && b.lo.y <= hi.y + r &&
               lo.z <= b.hi.z + r && b.lo.z <= hi.z + r;
    }
};
struct Ring {
    BB box;
    V mid;
    const V *x;
    int k;
    void init(const V *a, int j) {
        x = a;
        k = j;
        mid = {0, 0, 0};
        for (int i = 0; i < 5 + k; i++) {
            V v = x[rid[k][i]];
            mid = mid + v;
            box.push(v);
        }
        mid = mid * (1. / (5 + k));
    }
    bool pierced(const V *a, const V *b) const {
        if (((*a + *b) * .5 - mid).sq() > .36)
            return false;
        for (int j = 0; j < 5 + k; j++)
            if (a == x + rid[k][j] || b == x + rid[k][j])
                return false;
        V s = *a - mid, d = *b - *a;
        for (int j = 0; j < 5 + k; j++) {
            V e = x[rid[k][j]] - mid, v = x[rid[k][(j + 1) % (5 + k)]] - mid;
            V h = d.cross(v);
            double det = e.dot(h);
            if (abs(det) <= 1.e-14)
                continue;
            double u = s.dot(h) / det;
            if (u < 0 || u > 1)
                continue;
            V q = s.cross(e);
            double w = d.dot(q) / det;
            if (w < 0 || u + w > 1)
                continue;
            double t = v.dot(q) / det;
            if (t > 1e-9 && t < 1. - 1e-9)
                return true;
        }
        return false;
    }
};
struct Res {
    const V *x, *next;
    BB box;
    Ring rings[2];
    int group;
    void init(const V *a, const V *b, int g) {
        x = a;
        next = b;
        group = g;
        for (int i = 0; i < 20; i++)
            box.push(a[i]);
        if (b)
            box.push(*b);
        for (int k = 0; k < 2; k++)
            rings[k].init(a, k);
    }
    bool hit(const Res &b) const {
        for (auto &r : b.rings)
            if (box.next(r.box, 0)) {
                if (next && r.pierced(x + 8, next))
                    return true;
                for (auto &e : link)
                    if (r.pierced(x + e[0], x + e[1]))
                        return true;
            }
        return false;
    }
};
bool conflict(Res *rr, int n) {
    for (int i = 0; i < n; i++) {
        auto &a = rr[i];
        for (int j = 0; j <= i; j++) {
            auto &b = rr[j];
            if (a.group >= 0 && a.group == b.group)
                continue;
            if (!a.box.next(b.box, .037))
                continue;
            for (int u = 0; u < 20; u++) {
                V q = a.x[u];
                if (q.x < b.box.lo.x - .037 || q.x > b.box.hi.x + .037 || q.y < b.box.lo.y - .037 ||
                    q.y > b.box.hi.y + .037 || q.z < b.box.lo.z - .037 || q.z > b.box.hi.z + .037)
                    continue;
                for (int v = 0; v < (i == j ? u : 20); v++)
                    if ((q - b.x[v]).sq() < .037 * .037)
                        return true;
            }
            if (a.hit(b) || (i != j && b.hit(a)))
                return true;
        }
    }
    return false;
}
// This is an inexpensive ranking filter within a single track. The independent
// viewport check includes neighboring tracks and the full remaining arms.
constexpr int W = 5;
struct Trial {
    V arm[2][2][W][B];
    Fit fit[2];
    bool contacts(int parity) {
        Res rr[4 * W + 2 * N];
        int j = 0;
        for (int role = 0; role < 2; role++) {
            int d = role ^ parity;
            for (int i = W - 1; i >= 0; i--)
                rr[j++].init(arm[role][d][i], i ? arm[role][d][i - 1] : fit[role].x, i ? d : -1);
            for (int i = 0; i < fit[role].n; i++)
                rr[j++].init(fit[role].x + i * B,
                             i + 1 < fit[role].n ? fit[role].x + (i + 1) * B : arm[role][1 - d][0], -1);
            for (int i = 0; i < W; i++)
                rr[j++].init(arm[role][1 - d][i], i + 1 < W ? arm[role][1 - d][i + 1] : nullptr, 1 - d);
        }
        return conflict(rr, j);
    }
};
static int project_miter(bool paired, double lateral, int lanes, int period, int offset, double angle, int K, const int64_t *indices,
                                      const int64_t *cuts, const int64_t *original, const V *master,
                                      const V *body, const int64_t *idx, const double *torsions,
                                      const double *radii, const double *depth, const V *registered, double *q, int *trace,
                                      int *pick) {
    double a = angle * pi_rad / 180.;
    int failed = 0;
    for (int lane = 0; lane < lanes; lane++) {
        int parity = indices[lane * K] % 2;
        Pose pose = {cos(a / 2), sin(a / 2), cos(a), sin(a), depth[lane] * tan(a / 2) / .334, lateral};
        double best = 1e9;
        pick[lane] = -1;
        for (int j = 0; j < K; j++) {
            int slot = lane * K + j, ix = indices[slot];
            if (ix < 0 || ix >= 30 * period * 16 || ix % 2 != parity)
                return -1;
            auto c = cuts + 4 * slot;
            auto donor = original + ix * 4;
            if (c[2] != donor[2] || c[3] != donor[3] || min(c[2], c[3]) < 1 || max(c[2], c[3]) > N)
                return -1;
            if (min(c[0], c[1]) < 1 || c[0] + c[1] < max(c[2], c[3])) {
                trace[slot] = 1;
                continue;
            }
            Trial t;
            bool closed = true;

            for (int role = 0; role < 2; role++) {
                int d = role ^ parity;
                auto base = [&](int bp) {
                    return master + ((parity * 2 + d) * period + (bp % period + period) % period) * B;
                };
                for (int side = 0; side < 2; side++)
                    for (int k = 0; k < W; k++) {
                        int bp = (side ? 1 : -1) * (c[side] + k);
                        // A Join has independently indexed duplexes on the two arms.
                        auto arm = registered + (paired ? side * 4 * period * B : 0);
                        auto v = arm + (base(offset + bp) - master);
                        for (int z = 0; z < B; z++)
                            t.arm[role][side][k][z] = pose.put(v[z], bp, side);
                    }
                auto &f = t.fit[role];
                f.init(c[role + 2], t.arm[role][d][0], t.arm[role][1 - d][0], radii);
                V v[Max];
                Library{period, original, idx, master, body, torsions}.path(ix, role, v);
                Frame old(base((ix / 16) % period + (d ? 1 : -1) * donor[d])), now(t.arm[role][d][0]);
                for (int z = 0; z < f.l; z++)
                    f.seed[z] = f.root + now.mul(old.back(v[z]));
                bool ok = f.run(pose);
                closed &= ok;

                if (!ok)
                    break;
            }
            if (!closed) {
                trace[slot] = 2;
                continue;
            }
            bool hit = t.contacts(parity);
            trace[slot] = hit ? 3 : 4;
            double score = hit ? .5 : 0;
            if (score < best) {
                best = score;
                pick[lane] = j;
                for (int role = 0; role < 2; role++) {
                    auto &f = t.fit[role];
                    int k = lane * 2 + role;

                    memcpy(q + 6 * N * k, f.q, sizeof(double) * f.k);
                }
            }
            if (best == 0)
                break;
        }
        failed += best > 0;
    }
    return failed;
}

extern "C" int nadoc_registered_miter(int lanes, int period, int offset, double angle, int K, const int64_t *indices,
                                      const int64_t *cuts, const int64_t *original, const V *master,
                                      const V *body, const int64_t *idx, const double *torsions,
                                      const double *radii, const double *depth, const V *registered, double *q, int *trace,
                                      int *pick) {
    return project_miter(false, 0, lanes, period, offset, angle, K, indices, cuts, original, master, body,
                         idx, torsions, radii, depth, registered, q, trace, pick);
}

extern "C" int nadoc_paired_miter(int lanes, int period, int offset, double angle, int K, const int64_t *indices,
                                      const int64_t *cuts, const int64_t *original, const V *master,
                                      const V *body, const int64_t *idx, const double *torsions,
                                      const double *radii, const double *depth, const V *registered, double *q, int *trace,
                                      int *pick) {
    return project_miter(true, 0, lanes, period, offset, angle, K, indices, cuts, original, master, body,
                         idx, torsions, radii, depth, registered, q, trace, pick);
}
extern "C" int nadoc_offset_paired_miter(double lateral, int lanes, int period, int offset, double angle, int K, const int64_t *indices,
                                      const int64_t *cuts, const int64_t *original, const V *master,
                                      const V *body, const int64_t *idx, const double *torsions,
                                      const double *radii, const double *depth, const V *registered, double *q, int *trace,
                                      int *pick) {
    return project_miter(true, lateral, lanes, period, offset, angle, K, indices, cuts, original, master, body,
                         idx, torsions, radii, depth, registered, q, trace, pick);
}
#include "phase_join_pairs.hpp"
