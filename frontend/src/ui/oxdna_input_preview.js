import { Vector3 } from 'three'
import { frameSites, OXDNA_LENGTH_NM } from '../scene/oxdna_input_overlay.js'
import { domainEndKeys } from '../scene/crossover_connections.js'

function vector3(value) {
  if (!Array.isArray(value) || value.length < 3) return null
  const out = value.slice(0, 3).map(Number)
  return out.every(Number.isFinite) ? out : null
}

function unit(value) {
  const v = vector3(value)
  if (!v) return null
  const length = Math.hypot(...v)
  return length > 1e-12 ? v.map(x => x / length) : null
}

function keyOf(nucleotide) {
  return `${nucleotide.helix_id}:${nucleotide.bp_index}:${nucleotide.direction}:${Number(nucleotide.copy) || 0}`
}

function signed(value, reverse) {
  return reverse && value !== 0 ? -value : value
}

/** Encode NADOC render geometry using oxDNA's rigid-nucleotide frame convention. */
export function nadocToOxdnaFrames(geometry) {
  if (!Array.isArray(geometry)) return []
  const frames = []
  for (const nucleotide of geometry) {
    const r = vector3(nucleotide?.backbone_position)
    const a1 = unit(nucleotide?.base_normal ?? [nucleotide?.nx, nucleotide?.ny, nucleotide?.nz])
    const tangent = unit(nucleotide?.axis_tangent ?? [nucleotide?.tx, nucleotide?.ty, nucleotide?.tz])
    if (!r || !a1 || !tangent) continue
    const reverse = String(nucleotide.direction).toUpperCase() === 'REVERSE'
    frames.push({
      key: keyOf(nucleotide), r, a1,
      a3: tangent.map(value => signed(value, reverse)),
      helix_id: nucleotide.helix_id, bp_index: nucleotide.bp_index,
      direction: nucleotide.direction, copy: Number(nucleotide.copy) || 0,
      strand_id: nucleotide.strand_id, domain_index: nucleotide.domain_index,
      strand_type: nucleotide.strand_type,
      overhang_id: nucleotide.overhang_id ?? null,
      nucleobase: nucleotide.nucleobase ?? nucleotide.base ?? null,
    })
  }
  return frames
}

/** Decode oxDNA rigid frames to the fields consumed by NADOC's native renderer. */
export function oxdnaFramesToNadoc(frames) {
  if (!Array.isArray(frames)) return []
  return frames.map(frame => {
    const reverse = String(frame.direction).toUpperCase() === 'REVERSE'
    const tangent = unit(frame.a3)?.map(value => signed(value, reverse))
    const normal = unit(frame.a1)
    const out = {
      helix_id: frame.helix_id, bp_index: frame.bp_index, direction: frame.direction,
      copy: Number(frame.copy) || 0, backbone_position: vector3(frame.r),
      base_normal: normal, axis_tangent: tangent,
    }
    if (normal) [out.nx, out.ny, out.nz] = normal
    if (tangent) [out.tx, out.ty, out.tz] = tangent
    return out
  }).filter(row => row.backbone_position && row.base_normal && row.axis_tangent)
}

// Match crossover_extra_base_junctions: forced joins require BOTH directed
// endpoints. Ordinary crossover inserts belong to one domain end only.
function insertLookup(design) {
  const forced = new Map(), crossovers = new Map()
  const site = f => `${f.helix_id}:${f.bp_index}:${f.direction}`
  for (const fl of design?.forced_ligations ?? []) {
    if (!fl.extra_bases) continue
    const from = `${fl.three_prime_helix_id}:${fl.three_prime_bp}:${fl.three_prime_direction}`
    const to = `${fl.five_prime_helix_id}:${fl.five_prime_bp}:${fl.five_prime_direction}`
    forced.set(`${from}>${to}`, fl)
  }
  const inserts = design?.crossovers?.filter(x => x.extra_bases) ?? []
  if (inserts.length) {
    const ends = domainEndKeys(design)
    for (const xo of inserts) {
      for (const h of [xo.half_a, xo.half_b]) {
        const key = `${h.helix_id}:${h.index}:${h.strand}`
        if (ends.has(key)) { crossovers.set(key, xo); break }
      }
    }
  }
  return (a, b) => forced.get(`${site(a)}>${site(b)}`) ??
    (a.bp_index === b.bp_index && a.helix_id !== b.helix_id ? crossovers.get(site(a)) : null)
}

// Mirror _seed_join_backbones on the displayed flanks. For slack links
// solve sin(theta)/theta = chord/contour for the circular arc's half-angle.
function joinCentres(a, b, a1, a3, n) {
  const start = frameSites(a).backbone, end = frameSites(b).backbone
  const offset = frameSites({ r: [0, 0, 0], a1, a3 }).backbone
  const chord = end.clone().sub(start)
  const length = chord.length(), contour = (n + 1) * 0.7564 * OXDNA_LENGTH_NM
  if (length < 1e-6 || length >= contour) {
    return Array.from({ length: n }, (_, k) =>
      start.clone().lerp(end, (k + 1) / (n + 1)).sub(offset).toArray())
  }
  chord.normalize()
  const bow = new Vector3().crossVectors(chord, new Vector3(0, 1, 0))
  if (bow.lengthSq() < 1e-6) bow.crossVectors(chord, new Vector3(1, 0, 0))
  bow.normalize()
  let lo = 0, hi = Math.PI
  for (let i = 0; i < 40; i++) {
    const mid = (lo + hi) / 2
    if (Math.sin(mid) / mid > length / contour) lo = mid
    else hi = mid
  }
  const theta = (lo + hi) / 2, radius = contour / (2 * theta)
  const centre = start.lerp(end, 0.5).sub(offset).addScaledVector(bow, -radius * Math.cos(theta))
  return Array.from({ length: n }, (_, k) => {
    const angle = theta * (2 * (k + 1) / (n + 1) - 1)
    return centre.clone().addScaledVector(bow, radius * Math.cos(angle))
      .addScaledVector(chord, radius * Math.sin(angle)).toArray()
  })
}

// Match _resolve_extra_base_geometry's chord and perpendicular normal.
// Keep the entire junction ID for trajectory updates, including colons.
function appendInsert(frames, edges, from, to, link) {
  const a = frames[from], b = frames[to]
  const chord = b.r.map((v, i) => v - a.r[i])
  const a3 = unit(chord) ?? a.a3
  const dot = a.a1.reduce((sum, v, i) => sum + v * a3[i], 0)
  const a1 = unit(a.a1.map((v, i) => v - dot * a3[i])) ??
    unit([0, a3[2], -a3[1]]) ?? unit([-a3[2], 0, a3[0]])
  const centres = link.three_prime_helix_id != null
    ? joinCentres(a, b, a1, a3, link.extra_bases.length) : null
  for (let k = 0; k < link.extra_bases.length; k++) {
    const identity = { helix_id: '__xb__', bp_index: link.id, direction: k, copy: 0 }
    const t = (k + 1) / (link.extra_bases.length + 1)
    edges.push([from, frames.length])
    from = frames.length
    frames.push({
      ...identity, key: keyOf(identity), r: centres?.[k] ?? chord.map((v, i) => a.r[i] + t * v), a1, a3,
      strand_id: a.strand_id, strand_type: a.strand_type, domain_index: null,
      nucleobase: link.extra_bases[k],
    })
  }
  return from
}

function topologyEdges(frames, design) {
  const lookup = insertLookup(design)
  const byStrand = new Map()
  frames.forEach((frame, index) => {
    if (frame.strand_id == null) return
    const strand = byStrand.get(frame.strand_id) ?? []
    strand.push({ index, domain: Number(frame.domain_index) || 0, bp: Number(frame.bp_index) || 0,
      reverse: String(frame.direction).toUpperCase() === 'REVERSE' })
    byStrand.set(frame.strand_id, strand)
  })
  const edges = []
  for (const strand of byStrand.values()) {
    strand.sort((a, b) => a.domain - b.domain ||
      (a.domain === b.domain ? (a.reverse ? b.bp - a.bp : a.bp - b.bp) : 0) || a.index - b.index)
    for (let i = 1; i < strand.length; i++) {
      const prev = strand[i - 1], next = strand[i]
      const link = prev.domain !== next.domain && lookup(frames[prev.index], frames[next.index])
      const from = link ? appendInsert(frames, edges, prev.index, next.index, link) : prev.index
      edges.push([from, next.index])
    }
  }
  return edges
}

/** One visible rigid-body centre per nucleotide plus oxDNA backbone connectivity. */
export function buildOxdnaInputPreview(geometry, design) {
  const frames = nadocToOxdnaFrames(geometry)
  const edges = topologyEdges(frames, design)
  return {
    frames,
    points: frames.map(frame => ({ x: frame.r[0], y: frame.r[1], z: frame.r[2] })),
    edges,
  }
}

/** Overlay simulated rigid-body coordinates onto the topology/metadata frames built
 * from the design. Updates use the same nucleotide identity as applyFemPositions. */
export function applySimulationToOxdnaFrames(frames, updates) {
  if (!Array.isArray(frames)) return []
  const byKey = new Map((updates ?? []).map(update => [keyOf(update), update]))
  return frames.map(frame => {
    const update = byKey.get(frame.key)
    if (!update) return frame
    const a1 = unit([update.nx, update.ny, update.nz]) ?? frame.a1
    const a3 = unit([update.tx, update.ty, update.tz]) ?? frame.a3
    let r = vector3(update.cm_position)
    const backbone = vector3(update.backbone_position)
    if (!r && backbone && a1 && a3) {
      const a2 = [
        a3[1] * a1[2] - a3[2] * a1[1],
        a3[2] * a1[0] - a3[0] * a1[2],
        a3[0] * a1[1] - a3[1] * a1[0],
      ]
      r = backbone.map((value, i) => value + (0.34 * a1[i] - 0.3408 * a2[i]) * 0.8518)
    }
    if (!r || !a1 || !a3) return frame
    return { ...frame, r, a1, a3 }
  })
}

/** Simulation/export representations never include inactive reference strands. */
export function activeDesignGeometry(geometry, design, hideReference = true) {
  if (!Array.isArray(geometry)) return []
  if (!hideReference) return geometry
  const references = new Set((design?.strands ?? []).filter(strand => strand?.is_reference).map(strand => strand.id))
  return references.size ? geometry.filter(nucleotide => !references.has(nucleotide?.strand_id)) : geometry
}
