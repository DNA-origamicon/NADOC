/** Match seam roles only; never interpolate across changed insert topology. */
export function phaseTransition(previous, current, pair = 'all') {
  const select = frame => (frame?.seams || []).filter(s => pair === 'all' || s.labels.join('/') === pair)
  const old = new Map(select(previous).map(s => [s.labels.join('/'), s]))
  return select(current).map(next => {
    const before = old.get(next.labels.join('/'))
    const compatible = !!before && current.bp === previous.bp + 1 &&
      JSON.stringify(before.keys) === JSON.stringify(next.keys)
    const distances = compatible ? next.xyz.map((p, i) => Math.hypot(...p.map((v, j) => v - before.xyz[i][j]))) : []
    return { before, next, compatible, context: (current.context || []).filter(c => next.labels.includes(c.label)), previousContext: (previous?.context || []).filter(c => next.labels.includes(c.label)), max: distances.length ? Math.max(...distances) : null }
  })
}

export function phasePositions(transition, fraction) {
  const t = Math.max(0, Math.min(1, fraction))
  return transition.next.xyz.map((p, i) => transition.compatible
    ? p.map((v, j) => transition.before.xyz[i][j] * (1 - t) + v * t) : [...p])
}

/** Actual C1′ coordinates, matched by visible helix, polarity and bp offset from the terminal base.
 * Lines/rungs are display guides, never molecular bonds. */
export function bundleContextGeometry(tracks = [], previous = [], fraction = 1, radius = 16, compatible = false) {
  const old = new Map(previous.flatMap(track => track.bases.map(b => [`${track.label}/${track.direction}/${b.bp - track.tip_bp}`, b.xyz])))
  const strands = [], pairs = new Map()
  for (const track of tracks) {
    const bases = track.bases.filter(b => Math.abs(b.bp - track.tip_bp) <= radius).map(b => {
      const prior = old.get(`${track.label}/${track.direction}/${b.bp - track.tip_bp}`)
      const xyz = compatible && prior ? b.xyz.map((v, j) => prior[j] * (1 - fraction) + v * fraction) : b.xyz
      const key = `${track.label}/${b.bp}`
      if (!pairs.has(key)) pairs.set(key, {})
      pairs.get(key)[track.direction] = xyz
      return { ...b, xyz }
    })
    const segments = []
    for (let i = 1; i < bases.length; i++) if (bases[i].bp === bases[i - 1].bp + 1) segments.push(bases[i - 1].xyz, bases[i].xyz)
    strands.push({ label: track.label, direction: track.direction, bases, segments })
  }
  const rungs = [], centers = new Map()
  for (const [key, p] of pairs) if (p.FORWARD && p.REVERSE) {
    rungs.push(p.FORWARD, p.REVERSE)
    const [label, bp] = key.split('/').map(Number)
    if (!centers.has(label)) centers.set(label, [])
    centers.get(label).push({ bp, xyz: p.FORWARD.map((v, j) => (v + p.REVERSE[j]) / 2) })
  }
  const axes = [...centers].map(([label, points]) => {
    points.sort((a, b) => a.bp - b.bp)
    return { label, start: points[0].xyz, end: points.at(-1).xyz }
  })
  return { strands, rungs, axes }
}
