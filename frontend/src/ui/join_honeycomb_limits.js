/** Project the staggered planes into the selected pair of face frames. */
const rise = 0.334
const radius = 1.125
const stemAllowance = 8
const trimRelief = 6
const dot = (a, b) => a.reduce((sum, x, i) => sum + x * b[i], 0)
const cross = ([a, b, c], [x, y, z]) => [b*z - c*y, c*x - a*z, a*y - b*x]

function planes(frame, axis) {
  const list = frame.axes.map(a => dot(a.start, axis)).sort((a, b) => a - b)
  return list.filter((v, i) => !i || v - list[i - 1] > 1e-5)
}

export function hexSections(host, stem, first, params) {
  const normal = host?.faces?.find(f => f.id === first?.face_id)?.normal
  const frame = stem?.display_frame
  if (!normal || !host?.display_frame?.axes?.length || !frame?.axes?.length) return []
  const h = planes(host.display_frame, normal).reverse()
  // At odd quarter turns the paired ports share native y, which fixes
  // their polarity. Still show the selected footprint for a manual roll
  // so the server can report incompatible ports in the viewport.
  const rolls = params.autoRoll ? [0, 2] : [params.quarter_turns ?? 0]
  return rolls.map(roll => {
    const axis = roll % 2 ? cross(frame.row, frame.axis) : frame.row
    const u = planes(frame, axis.map(x => roll < 2 ? x : -x))
    const center = (u[0] + u.at(-1)) / 2
    let paired = Math.min(h.length, Math.floor(u.length / 2))
    // A residual interface needs at least one untouched crossbar plane.
    if (paired === h.length && 2 * paired < u.length) paired--
    return { h, u: u.map(x => x - center), depth: paired / 2 }
  })
}

export function hexAngleRange(host, stem, first, params) {
  const count = 2 * params.corner_depth, bp = params.attachment_bp
  const sections = hexSections(host, stem, first, params).filter(s => s.depth >= params.corner_depth)
  if (!sections.length || !Number.isInteger(count) || count < 1 || !Number.isInteger(bp)) return [5, 175]
  const length = stem.max_bp - stem.min_bp + 1

  function fits({h, u}, angle) {
    const a = angle * Math.PI / 180, c = Math.cos(a), s = Math.sin(a)
    const inset = h[0] - h[count - 1] + radius
    // Match HexSection.flank. Round half-base ties outward so a feasible
    // donor at a rounding boundary is still reachable from the number box.
    let low = 0, high = 0
    for (let i = 0; i < count; i++) {
      const v = h[i] - h[count - 1]
      for (const side of [1, -1]) {
        const x = side > 0 ? u[i] : u.at(-1 - i)
        const tangent = (1 - side * c) / s
        const travel = v * tangent
        const fixed = (-side * (x + (v - inset) * c) / s - travel) / rise
        const moving = ((v + x * c) / s - travel) / rise
        const arm = side > 0 ? bp - host.min_bp : host.max_bp - bp
        const trim = Math.max(1, Math.ceil((v + 1) * tangent / rise - 0.50000001) - trimRelief)
        if (Math.ceil(fixed - 0.50000001) + trim + 1 > arm) return false
        low = Math.min(low, Math.floor(moving + 0.50000001))
        high = Math.max(high, Math.ceil(moving - 0.50000001) + trim)
      }
    }
    return stemAllowance - low + high + 2 <= length
  }

  function edge(side) {
    let lo = 5, hi = 90
    const ok = t => sections.some(section => fits(section, side === 1 ? t : 180 - t))
    if (ok(lo) || !ok(hi)) return lo
    for (let i = 0; i < 24; i++) {
      const mid = (lo + hi) / 2
      if (ok(mid)) hi = mid
      else lo = mid
    }
    return Math.floor(lo * 10) / 10
  }
  return [edge(1), Math.round((180 - edge(-1)) * 10) / 10]
}
