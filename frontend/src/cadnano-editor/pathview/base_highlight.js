import { parseBaseKey } from '../../scene/base_ref.js'
import { BP_W, CELL_H } from './layout.js'
import { CLR_SEL_END, CLR_SEL_RING } from './palette.js'

// A partial sequence is a visual selection only. Domain edit handles and
// connected-strand expansion must never consume these cells.
export function baseHighlight(design, keys) {
  const tracks = new Map(), inserts = new Map(), extensions = new Map()
  for (const key of keys) {
    const base = parseBaseKey(key)
    if (!base) continue
    if (base.crossover_id != null) {
      if (!inserts.has(base.crossover_id)) inserts.set(base.crossover_id, new Set())
      inserts.get(base.crossover_id).add(base.k)
    } else if (base.helix_id.startsWith('__ext_')) {
      const id = base.helix_id.slice(6)
      if (!extensions.has(id)) extensions.set(id, new Set())
      extensions.get(id).add(base.bp_index)
    } else {
      const id = base.helix_id + ':' + base.direction
      if (!tracks.has(id)) tracks.set(id, { ...base, positions: new Set() })
      tracks.get(id).positions.add(base.bp_index)
    }
  }
  // Arc ticks run from half A to B, which may oppose chemical sequence order.
  const reversed = new Set()
  if (inserts.size) {
    for (const xo of design?.crossovers ?? []) {
      if (!inserts.has(xo.id)) continue
      const b = xo.half_b
      if (design.strands.some(s => s.domains.some(d => d.helix_id === b.helix_id
          && d.direction === b.strand && d.end_bp === b.index))) reversed.add(xo.id)
    }
  }
  const ranges = []
  for (const { helix_id, direction, positions } of tracks.values()) {
    let range
    for (const bp of [...positions].sort((a, b) => a - b)) {
      if (range && bp === range.end + 1) range.end = bp
      else {
        range = { helix_id, direction, start: bp, end: bp }
        ranges.push(range)
      }
    }
  }
  return { ranges, extensions, tickSelected(junction, i) {
    const k = reversed.has(junction.id) ? junction.extra_bases.length - 1 - i : i
    return inserts.get(junction.id)?.has(k) ?? false
  } }
}

export function drawBaseHighlight(ctx, highlight, rows, bpToX, zoom) {
  if (!highlight?.ranges.length) return
  ctx.save()
  ctx.fillStyle = CLR_SEL_END
  ctx.strokeStyle = CLR_SEL_RING
  ctx.lineWidth = Math.min(2 / zoom, BP_W / 3)
  const inset = ctx.lineWidth / 2
  for (const { helix_id, direction, start, end } of highlight.ranges) {
    const row = rows.get(helix_id)
    if (!row) continue
    const y = (direction === 'FORWARD' ? row.fwdY : row.revY) - CELL_H / 2
    const x = bpToX(start), width = bpToX(end + 1) - x
    ctx.fillRect(x, y, width, CELL_H)
    ctx.strokeRect(x + inset, y + inset, width - 2 * inset, CELL_H - 2 * inset)
  }
  ctx.restore()
}
