import { BDNA_RISE_PER_BP as RISE, HELIX_RADIUS } from '../constants.js'
import { stapleCrossoverNeighbor } from '../scene/staple_crossover_positions.js'
import { linearDirection, linearPatternOffsets } from './linear_pattern_math.js'

const same = (a, b) => a?.length === b.length && a.every((v, i) => Math.abs(v - b[i]) < 1e-8)
const cellKey = h => h.grid_pos.join(',')
const bpZ = (h, bp) => h.axis_start.z + (bp - (h.bp_start ?? 0)) * (h.axis_end.z - h.axis_start.z) / h.length_bp
const band = (h, d) => [bpZ(h, Math.min(d.start_bp, d.end_bp)), bpZ(h, Math.max(d.start_bp, d.end_bp))].sort((a, b) => a - b)
const overlaps = (ranges, low, high) => ranges.some(([a, b]) => low <= b + .2 && high >= a - .2)

/** Indexed, display-only lattice draft. No document copies or molecular geometry.
 * Uses the Locations tool's crossover lookup, checking the entire occupied span.
 * Native validation/commit remains authoritative. Unsupported poses fall back to it.
 */
export function createOverhangPatternDraft(design) {
  const helices = new Map((design.helices ?? []).map(h => [h.id, h]))
  const strands = new Map((design.strands ?? []).map(s => [s.id, s]))
  const overhangs = new Map((design.overhangs ?? []).map(o => [o.id, o]))
  const occupancy = new Map(), ends = new Map(), domains = new Map()
  const identity = item => (!item.rotation || same(item.rotation, [0, 0, 0, 1])) && (!item.translation || same(item.translation, [0, 0, 0]))
  const supported = !(design.deformations?.length || design.nucleotide_transforms?.length)
    && (design.lattice_frames?.length ?? 0) <= 1 && !(design.lattice_frames ?? []).some(f => f.plane !== 'XY')
    && !(design.cluster_transforms ?? []).some(c => c.domain_ids?.length || !identity(c))
  if (!supported) return () => null
  for (const s of strands.values()) {
    for (const d of s.domains ?? []) {
      if (!domains.has(d.helix_id)) domains.set(d.helix_id, [])
      domains.get(d.helix_id).push(d)
    }
    if (s.strand_type !== 'staple' || s.is_reference || !s.domains?.length) continue
    for (const five of [true, false]) {
      const d = s.domains[five ? 0 : s.domains.length - 1]
      if (d.overhang_id) continue
      const key = `${d.helix_id}/${d.direction}/${five}`
      if (!ends.has(key)) ends.set(key, [])
      ends.get(key).push(five ? d.start_bp : d.end_bp)
    }
  }
  for (const list of ends.values()) list.sort((a, b) => a - b)
  for (const h of helices.values()) {
    if (!h.grid_pos || !h.axis_start || !h.axis_end || !(h.length_bp > 0)) continue
    const key = cellKey(h)
    if (!occupancy.has(key)) occupancy.set(key, [])
    const runs = domains.get(h.id) ?? [{ start_bp: h.bp_start ?? 0, end_bp: (h.bp_start ?? 0) + h.length_bp - 1 }]
    occupancy.get(key).push(...runs.map(d => band(h, d)))
  }
  return params => {
    if (!params.next_helical_period || !params.overhang_ids?.length || !linearPatternOffsets(params)
        || ['cluster_ids', 'strand_ids', 'domains', 'protein_ids', 'nanoparticle_ids'].some(k => params[k]?.length)) return null
    const axis = linearDirection(params.direction, params.vector)
    if (Math.abs(axis[2]) < 1 - 1e-6) return null
    const period = String(design.lattice_type).toUpperCase() === 'SQUARE' ? 32 : 21
    const sources = []
    for (const id of params.overhang_ids) {
      const o = overhangs.get(id), s = strands.get(o?.strand_id)
      if (!o || !s || o.parent_overhang_id || o.auxiliary_endpoint || o.unpaired_source_helix_id || !identity(o)) return null
      const indices = s.domains.flatMap((d, i) => d.overhang_id === id ? [i] : [])
      if (indices.length !== 1 || s.domains.length < 2 || ![0, s.domains.length - 1].includes(indices[0])) return null
      const five = indices[0] === 0, d = s.domains[indices[0]], anchor = s.domains[five ? 1 : s.domains.length - 2]
      const h = helices.get(anchor.helix_id), tip = helices.get(d.helix_id)
      if (!h?.grid_pos || !tip?.grid_pos || anchor.overhang_id || !h.axis_start || !h.axis_end
          || h.axis_start.x !== h.axis_end.x || h.axis_start.y !== h.axis_end.y
          || Math.abs(Math.abs(h.axis_end.z - h.axis_start.z) / h.length_bp - RISE) > 1e-8
          || Object.keys(d.loops ?? {}).length || d.skips?.length) return null
      const bp = five ? anchor.start_bp : anchor.end_bp
      const sign = Math.sign(h.axis_end.z - h.axis_start.z) * Math.sign(axis[2])
      const list = ends.get(`${h.id}/${anchor.direction}/${five}`) ?? []
      const candidates = list.filter(b => sign * (b - bp) > 0 && (b - bp) % period === 0)
      if (sign < 0) candidates.reverse()
      const counts = new Map()
      for (const b of candidates) counts.set(b, (counts.get(b) ?? 0) + 1)
      sources.push({ o, h, tip, d, bp, candidates, counts, cursor: 0, used: new Set() })
    }
    const reserved = new Map(), cylinders = []
    // Match native instance-major ordering so multi-source collisions are deterministic.
    for (let instance = 1; instance < params.instances; instance++) for (const source of sources) {
      const { h, tip, d, bp, candidates } = source
      while (source.cursor < candidates.length) {
        const target = candidates[source.cursor++]
        if (source.used.has(target)) continue
        source.used.add(target)
        // Ambiguous terminal sites are not a valid unique native attachment.
        if (source.counts.get(target) !== 1) continue
        const cell = stapleCrossoverNeighbor(design.lattice_type, ...h.grid_pos, target)
        if (!cell || !same(cell, tip.grid_pos)) continue
        const dz = bpZ(h, target) - bpZ(h, bp)
        const [a, b] = band(tip, d), low = a + dz, high = b + dz, key = cell.join(',')
        if (overlaps(occupancy.get(key) ?? [], low, high) || overlaps(reserved.get(key) ?? [], low, high)) continue
        if (!reserved.has(key)) reserved.set(key, [])
        reserved.get(key).push([low, high])
        cylinders.push({ start: [tip.axis_start.x, tip.axis_start.y, low - RISE / 2],
          end: [tip.axis_start.x, tip.axis_start.y, high + RISE / 2], radius: HELIX_RADIUS })
        break
      }
    }
    return { cylinders, ellipsoids: [] }
  }
}
