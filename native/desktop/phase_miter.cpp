// Fixed-length torsion tree, damped Gauss-Newton with analytical position derivatives.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <vector>
using namespace std;
struct V {
    double x, y, z;
    V operator+(V b) const { return {x + b.x, y + b.y, z + b.z}; }
    V operator-(V b) const { return {x - b.x, y - b.y, z - b.z}; }
    V operator*(double b) const { return {x * b, y * b, z * b}; }
    double dot(V b) const { return x * b.x + y * b.y + z * b.z; }
    V cross(V b) const { return {y * b.z - z * b.y, z * b.x - x * b.z, x * b.y - y * b.x}; }
    double sq() const { return dot(*this); }
    V unit() const { return *this * (1. / sqrt(sq())); }
};
const int MAXK = 54, MAXL = 182, NB = 1024;
struct Axis {
    int from, to, lo, hi;
};
struct Solver {
    int N, L, K, width, nobs;
    V orig, ax, ay, az, Y, u;
    double c, s, cosb, wall, scale, w, reg, hard;
    const V *seed, *obs;
    const double *r, *ro;
    const unsigned char *skip;
    vector<int> bucket[NB];
    int hash(int x, int y, int z) { return ((x * 317) ^ (y * 137) ^ (z * 61)) & (NB - 1); }
    int cell(double val) { return int(floor(val / .4)); }
    Axis axis[MAXK];
    V x[MAXL], p[MAXK], v[MAXK], J[MAXL][MAXK];
    double H[MAXK][MAXK], rhs[MAXK], cost;
    void init() {
        for (int i = 0; i < nobs; i++) {
            V z = obs[i];
            bucket[hash(cell(z.x), cell(z.y), cell(z.z))].push_back(i);
        }
        for (int k = 0; k < N; k++) {
            int i = 22 * k, prev = k ? i - 14 : L + 1;
            Axis *a = axis + 6 * k;
            a[0] = {prev - 1, prev, i, L};
            a[1] = {prev, i, i + 1, L};
            a[2] = {i, i + 3, i + 4, L};
            a[3] = {i + 3, i + 4, i + 5, L};
            a[4] = {i + 4, i + 5, i + 6, L};
            a[5] = {i + 10, i + 11, i + 12, i + 22};
        }
    }
    bool grad;
    void penalty(double val, int i, V dir, int j = -1, V second = {0, 0, 0}) {
        cost += val * val;
        if (!grad)
            return;
        double g[MAXK];
        for (int k = 0; k < K; k++) {
            g[k] = dir.dot(J[i][k]);
            if (j >= 0)
                g[k] += second.dot(J[j][k]);
            if (abs(g[k]) < 1e-14)
                continue;
            rhs[k] -= g[k] * val;
            for (int l = 0; l <= k; l++)
                H[k][l] += g[k] * g[l];
        }
    }
    void pairterm(int i, int j, V diff, double dist) {
        double d2 = diff.sq();
        if (d2 >= dist * dist)
            return;
        double d = sqrt(max(d2, 1e-24));
        V dir = diff * (1 / d);
        penalty(d - dist, i, dir, j, dir * (-1));
        if (d < hard)
            penalty((d - hard) * 3, i, dir * 3, j, dir * (-3));
    }
    void evaluate(const double *q, bool derive) {
        grad = derive;
        cost = 0;
        memcpy(x, seed, sizeof(V) * (L + 2));
        if (grad) {
            memset(H, 0, sizeof(H));
            memset(rhs, 0, sizeof(rhs));
        }
        for (int k = 0; k < K; k++) {
            Axis a = axis[k];
            p[k] = x[a.from];
            v[k] = (x[a.to] - p[k]).unit();
            double co = cos(q[k]), si = sin(q[k]);
            for (int i = a.lo; i < a.hi; i++) {
                V z = x[i] - p[k];
                x[i] = p[k] + z * co + v[k].cross(z) * si + v[k] * (v[k].dot(z) * (1 - co));
            }
            cost += reg * reg * q[k] * q[k];
            if (grad) {
                H[k][k] += reg * reg;
                rhs[k] -= reg * reg * q[k];
            }
        }
        if (grad)
            for (int i = 0; i < L; i++)
                for (int k = 0; k < K; k++)
                    J[i][k] =
                        (i >= axis[k].lo && i < axis[k].hi) ? v[k].cross(x[i] - p[k]) : V{0, 0, 0};
        int last = L - 14;
        V err = (x[last] - Y) * w;
        penalty(err.x, last, {w, 0, 0});
        penalty(err.y, last, {0, w, 0});
        penalty(err.z, last, {0, 0, w});
        V z = x[last - 1] - x[last];
        double len = sqrt(z.sq());
        penalty((z.dot(u) / len - cosb) * .35 * w, last - 1, u * (.35 * w / len), last,
                u * (-.35 * w / len));
        if (scale == 0)
            return;
        for (int i = 0; i < L; i++) {
            if (!r[i])
                continue;
            V rel = x[i] - orig;
            double xx = rel.dot(ax), yy = rel.dot(ay), zz = rel.dot(az);
            double b = c * yy - s * abs(xx), rho = hypot(b, zz);
            double excess = rho + r[i] - wall;
            if (excess > 0) {
                V dr = ((ay * c - ax * (xx > 0 ? s : -s)) * b + az * zz) * (1. / rho);
                penalty(excess, i, dr);
                if (wall < 1.110)
                    penalty(excess * 4, i, dr * 4);
                if (rho > 1.115)
                    penalty((rho - 1.115) * 2, i, dr * 2);
            }
            const unsigned char *row = skip + i * width;
            for (int j = 0; j < i; j++)
                if (r[j] && !row[j])
                    pairterm(i, j, x[i] - x[j], (r[i] + r[j]) * scale);
            int a0 = cell(x[i].x), a1 = cell(x[i].y), a2 = cell(x[i].z);
            for (int ix = a0 - 1; ix <= a0 + 1; ix++)
                for (int iy = a1 - 1; iy <= a1 + 1; iy++)
                    for (int iz = a2 - 1; iz <= a2 + 1; iz++)
                        for (int j : bucket[hash(ix, iy, iz)]) {
                            V diff = x[i] - obs[j];
                            if (diff.sq() > .16 || row[L + j])
                                continue;
                            if (cell(obs[j].x) != ix || cell(obs[j].y) != iy ||
                                cell(obs[j].z) != iz)
                                continue;
                            pairterm(i, -1, diff, (r[i] + ro[j]) * scale);
                        }
        }
    }
    void solve(double *q, int limit, double lambda) {
        double M[MAXK][MAXK], dq[MAXK], test[MAXK];
        for (int t = 0; t < limit; t++) {
            evaluate(q, true);
            double last = cost;
            if (last < 1e-23)
                break;
            bool improved = false;
            for (int tr = 0; tr < 8; tr++) {
                for (int i = 0; i < K; i++) {
                    for (int j = 0; j <= i; j++) {
                        double sum = H[i][j];
                        for (int k = 0; k < j; k++)
                            sum -= M[i][k] * M[j][k];
                        M[i][j] = (j == i) ? sqrt(max(sum + lambda, 1e-15)) : sum / M[j][j];
                    }
                    double v = rhs[i];
                    for (int j = 0; j < i; j++)
                        v -= M[i][j] * dq[j];
                    dq[i] = v / M[i][i];
                }
                double maxd = .65;
                for (int i = K - 1; i >= 0; i--) {
                    double v = dq[i];
                    for (int j = i + 1; j < K; j++)
                        v -= M[j][i] * dq[j];
                    dq[i] = v / M[i][i];
                    maxd = max(maxd, abs(dq[i]));
                }
                for (int i = 0; i < K; i++)
                    test[i] = q[i] + dq[i] * .65 / maxd;
                evaluate(test, false);
                if (cost < last) {
                    memcpy(q, test, sizeof(double) * K);
                    lambda = max(1.e-12, lambda * .45);
                    improved = true;
                    break;
                }
                lambda *= 5;
            }
            if (!improved || cost > last * (1 - 2.e-7))
                break;
        }
    }
};
extern "C" int nadoc_miter_optimize(int n, int nobs, const V *seed, const V *obs, const double *r,
                                    const double *ro, const unsigned char *skip, const V *params,
                                    const double *schedule, int levels, double *q, V *out) {
    if (n < 2 || n > 7 || nobs < 0 || levels < 1 || levels > 8)
        return 1;
    Solver S;
    S.N = n;
    S.nobs = nobs;
    S.K = 6 * n;
    S.L = 22 * n;
    S.width = S.L + nobs;
    S.seed = seed;
    S.obs = obs;
    S.r = r;
    S.ro = ro;
    S.skip = skip;
    S.orig = params[0];
    S.ax = params[1];
    S.ay = params[2];
    S.az = params[3];
    S.Y = params[4];
    S.u = params[5];
    S.c = params[6].x;
    S.s = params[6].y;
    S.cosb = params[6].z;
    S.init();
    for (int i = 0; i < levels; i++) {
        auto h = schedule + i * 7;
        S.w = h[0];
        S.reg = h[1];
        S.scale = h[2];
        S.wall = h[3];
        S.hard = h[4];
        S.solve(q, int(h[5]), h[6]);
    }
    S.evaluate(q, false);
    memcpy(out, S.x, sizeof(V) * S.L);
    return 0;
}
