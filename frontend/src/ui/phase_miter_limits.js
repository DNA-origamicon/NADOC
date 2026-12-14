import { BDNA_RISE_PER_BP as rise, HONEYCOMB_COL_PITCH, HONEYCOMB_LATTICE_RADIUS, HONEYCOMB_ROW_PITCH,
  SQUARE_HELIX_SPACING } from '../constants.js'

// Nondominated pairs of (reference station minus trim), derived from the
// production donor banks, their three phase images and the ±1 bp retries.
// This bounds the search even on an outside track with zero axis setback.
function stationLimit(left, right, honeycomb, parity) {
  const common = Math.max(Math.min(left + 4, right + 5), Math.min(left + 5, right + 4))
  if (honeycomb) return common
  return Math.max(common, parity ? Math.min(left + 6, right + 2) : Math.min(left + 2, right + 6))
}

/** Necessary geometric and lookup bounds. Individual port fits can fail sooner. */
export function miterLimits(design, bp, direction = 0) {
  const axes = design?.helices
  if (!axes?.length || axes.some(h => !h.grid_pos || !Number.isInteger(h.length_bp))) return null
  const honeycomb = design.lattice_type === 'HONEYCOMB'
  const outer = Math.min(...axes.map(h => h.grid_pos[0]))
  const continuous = design.continuous !== false &&
    axes.every(h => h.grid_pos[0] - outer < 8) &&
    !design.strands?.some(s => s.sequence && /[^T]/i.test(s.sequence))
  // Direction is measured from +Y toward −X. Only occupied axes set the support,
  // except for the original honeycomb lookup's virtual even axis at zero.
  const angle = direction * Math.PI / 180
  const dx = -Math.sin(angle) * (honeycomb ? HONEYCOMB_COL_PITCH : SQUARE_HELIX_SPACING)
  const dy = Math.cos(angle)
  function project({ grid_pos: [r, c] }) {
    const y = honeycomb ? r * HONEYCOMB_ROW_PITCH + Math.abs((r + c) % 2) * HONEYCOMB_LATTICE_RADIUS
      : r * SQUARE_HELIX_SPACING
    return c * dx + y * dy
  }
  const support = honeycomb && direction === 0 ? outer * HONEYCOMB_ROW_PITCH : Math.min(...axes.map(project))
  let limit = continuous ? 180 : 150
  for (const h of axes) {
    const [r, c] = h.grid_pos
    const parity = Math.abs((r + c) % 2)
    const y = project(h) - support
    const right = h.length_bp - 1 - bp
    const shorter = Math.min(bp, right)
    if (shorter < 1) return { continuous, max: 0 }
    const axis = 360 / Math.PI * Math.atan2(shorter * rise, y)
    const last = stationLimit(bp, right, honeycomb, parity)
    const placement = 360 / Math.PI * Math.atan2((last + 0.5) * rise, y + 1)
    limit = Math.min(limit, axis, continuous ? placement : 150)
  }
  return { continuous, max: continuous ? Math.floor(limit * 100) / 100 : Math.floor(limit / 5) * 5 }
}
