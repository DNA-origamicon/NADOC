// Experimental bounded pose-first PBC worker. Binary protocol documented in
// README.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>
extern "C" void dgesvd_(char *, char *, int *, int *, double *, int *, double *,
                        double *, int *, double *, int *, double *, int *,
                        int *);
using Vec = std::array<double, 3>;
using Mat = std::array<double, 9>;
using Points = std::vector<Vec>;
Vec sub(Vec a, Vec b) {
  for (int k = 0; k < 3; k++)
    a[k] -= b[k];
  return a;
}
Vec add(Vec a, Vec b) {
  for (int k = 0; k < 3; k++)
    a[k] += b[k];
  return a;
}
Vec rotate(Vec a, const Mat &r) {
  Vec out{};
  for (int i = 0; i < 3; i++)
    for (int j = 0; j < 3; j++)
      out[i] += r[i * 3 + j] * a[j];
  return out;
}
Mat transpose(Mat r) {
  return {r[0], r[3], r[6], r[1], r[4], r[7], r[2], r[5], r[8]};
}
double det(const Mat &a) {
  return a[0] * (a[4] * a[8] - a[5] * a[7]) -
         a[1] * (a[3] * a[8] - a[5] * a[6]) +
         a[2] * (a[3] * a[7] - a[4] * a[6]);
}
double norm2(Vec p) { return p[0] * p[0] + p[1] * p[1] + p[2] * p[2]; }
Vec mean(const Points &p) {
  Vec c{};
  for (auto a : p)
    c = add(c, a);
  for (auto &x : c)
    x /= p.size();
  return c;
}
Mat fit(const Points &mob, const Points &tgt) {
  // H = mobile.T @ target, passed column-major to LAPACK.
  double h[9]{};
  for (size_t n = 0; n < mob.size(); n++)
    for (int i = 0; i < 3; i++)
      for (int j = 0; j < 3; j++)
        h[i + j * 3] += mob[n][i] * tgt[n][j];
  double u[9], vt[9], s[3], work[64];
  int n = 3, lwork = 64, info;
  char all = 'A';
  dgesvd_(&all, &all, &n, &n, h, &n, s, u, &n, vt, &n, work, &lwork, &info);
  if (info)
    throw std::runtime_error("LAPACK SVD failed");
  Mat r{};
  for (int i = 0; i < 3; i++)
    for (int j = 0; j < 3; j++)
      for (int k = 0; k < 3; k++)
        r[i * 3 + j] += vt[k + i * 3] * u[j + k * 3];
  double sign = det(r) < 0 ? -1 : 1;
  r.fill(0);
  for (int i = 0; i < 3; i++)
    for (int j = 0; j < 3; j++)
      for (int k = 0; k < 3; k++)
        r[i * 3 + j] += vt[k + i * 3] * (k == 2 ? sign : 1) * u[j + k * 3];
  return r;
}
Points centered(Points p, Vec c) {
  for (auto &a : p)
    a = sub(a, c);
  return p;
}
double score(const Points &candidate, const Points &eq,
             const std::vector<uint8_t> &rigid) {
  Points m, t;
  for (size_t i = 0; i < eq.size(); i++)
    if (rigid[i]) {
      m.push_back(candidate[i]);
      t.push_back(eq[i]);
    }
  m = centered(m, mean(m));
  t = centered(t, mean(t));
  auto r = fit(m, t);
  double ss = 0;
  for (size_t i = 0; i < m.size(); i++)
    ss += norm2(sub(rotate(m[i], r), t[i]));
  return std::sqrt(ss / m.size());
}
double median(std::vector<double> &v) {
  std::sort(v.begin(), v.end());
  return (v[(v.size() - 1) / 2] + v[v.size() / 2]) * 0.5;
}
Points candidate(const Points &p, const Points &ref, Vec box,
                 const std::vector<uint8_t> &snap,
                 const std::vector<uint8_t> &starts) {
  Points out = p;
  for (size_t begin = 0; begin < p.size();) {
    size_t end = begin + 1;
    while (end < p.size() && !starts[end])
      end++;
    for (int k = 0; k < 3; k++)
      if (box[k] > 0) {
        std::vector<double> shifts;
        shifts.reserve(end - begin);
        for (size_t i = begin; i < end; i++)
          if (snap[i])
            shifts.push_back(std::nearbyint((p[i][k] - ref[i][k]) / box[k]));
        if (shifts.empty())
          continue;
        double shift = std::nearbyint(median(shifts)) * box[k];
        for (size_t i = begin; i < end; i++)
          out[i][k] -= shift;
      }
    begin = end;
  }
  return out;
}
Points reassemble(const Points &p, Vec box, const Points &eq, Vec eqc,
                  std::vector<uint8_t> rigid, const std::vector<uint8_t> &snap,
                  const std::vector<uint8_t> &starts, Vec &c) {
  if (p.empty()) {
    for (int k = 0; k < 3; k++)
      c[k] = box[k] / 2;
    return {};
  }
  if (std::none_of(rigid.begin(), rigid.end(), [](uint8_t x) { return x; }))
    std::fill(rigid.begin(), rigid.end(), 1);
  Points pr, er;
  for (size_t i = 0; i < p.size(); i++)
    if (rigid[i]) {
      pr.push_back(p[i]);
      er.push_back(eq[i]);
    }
  const double tau = 2 * std::acos(-1.0);
  c = {};
  for (int k = 0; k < 3; k++) {
    if (box[k] > 0) {
      double si = 0, co = 0;
      for (auto a : pr) {
        double ang = a[k] * (tau / box[k]);
        si += std::sin(ang);
        co += std::cos(ang);
      }
      double angle = std::atan2(si / pr.size(), co / pr.size());
      if (angle < 0)
        angle += tau;
      c[k] = angle * (box[k] / tau);
    } else {
      for (auto a : pr)
        c[k] += a[k];
      c[k] /= pr.size();
    }
  }
  for (auto &a : pr)
    for (int k = 0; k < 3; k++) {
      double d = a[k] - c[k];
      if (box[k] > 0)
        d -= std::nearbyint(d / box[k]) * box[k];
      a[k] = c[k] + d;
    }
  auto mob = centered(pr, c), tgt = centered(er, eqc);
  Mat r = fit(mob, tgt);
  double minbox = INFINITY;
  for (double b : box)
    if (b > 0)
      minbox = std::min(minbox, b);
  if (std::isfinite(minbox)) {
    Points mi, ti;
    auto rt = transpose(r);
    for (size_t i = 0; i < pr.size(); i++)
      if (std::sqrt(norm2(sub(pr[i], add(rotate(tgt[i], rt), c)))) <
          0.25 * minbox) {
        mi.push_back(mob[i]);
        ti.push_back(tgt[i]);
      }
    if (mi.size() >= 10 && mi.size() < pr.size())
      r = fit(mi, ti);
  }
  Points posed, translated;
  auto rt = transpose(r);
  for (auto a : eq) {
    auto t = sub(a, eqc);
    posed.push_back(add(rotate(t, rt), c));
    translated.push_back(add(t, c));
  }
  auto best = candidate(p, posed, box, snap, starts);
  double rms = score(best, eq, rigid);
  auto tr = candidate(p, translated, box, snap, starts);
  double trms = score(tr, eq, rigid);
  if (trms + 1e-9 < rms) {
    best = tr;
    rms = trms;
  }
  if (score(p, eq, rigid) + 1e-9 < rms)
    best = p;
  return best;
}
void read_bytes(void *p, size_t n) {
  if (n && !std::cin.read(static_cast<char *>(p), n))
    throw std::runtime_error("truncated request");
}
int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  try {
    for (;;) {
      uint32_t n;
      if (!std::cin.read(reinterpret_cast<char *>(&n), 4)) {
        if (std::cin.eof() && std::cin.gcount() == 0)
          return 0;
        throw std::runtime_error("truncated header");
      }
      if (n > 10000000)
        throw std::runtime_error("request exceeds atom limit");
      Vec box, eqc, c;
      Points p(n), eq(n);
      std::vector<uint8_t> rigid(n), snap(n), starts(n);
      read_bytes(box.data(), 24);
      read_bytes(eqc.data(), 24);
      read_bytes(p.data(), n * 24);
      read_bytes(eq.data(), n * 24);
      read_bytes(rigid.data(), n);
      read_bytes(snap.data(), n);
      read_bytes(starts.data(), n);
      auto result = reassemble(p, box, eq, eqc, rigid, snap, starts, c);
      std::cout.write(reinterpret_cast<char *>(result.data()), n * 24);
      std::cout.write(reinterpret_cast<char *>(c.data()), 24);
      std::cout.flush();
      if (!std::cout)
        throw std::runtime_error("output pipe failed");
    }
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
