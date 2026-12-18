/** The blue beams are existing hosts. The gold line is the new brace. */
export const braceStyles = `<div class="brace-styles" role="group" aria-label="Brace style">
  <button type="button" class="def-btn" data-style="H" title="H · Connect two separate beams">
    <svg viewBox="0 0 36 30" aria-hidden="true">
      <path d="M7 2V28 M29 2V28"/><path d="M9 15H27"/>
    </svg>H · Separate
  </button>
  <button type="button" class="def-btn" data-style="A" title="A · Brace the two arms of a corner">
    <svg viewBox="0 0 36 30" aria-hidden="true">
      <path d="M6 2V26H33"/><path d="M8 7L25 24"/>
    </svg>A · Corner
  </button>
</div>`

export function braceHosts(clusters, pairs, style, other) {
  const eligible = new Set(
    clusters.filter((c) => c.eligible && c.brace_eligible !== false).map((c) => c.cluster_id)
  )
  const paired = new Set(pairs.flat())
  const availableArms = new Set(
    pairs.filter((pair) => (!other || pair.includes(other)) && pair.every((id) => eligible.has(id))).flat()
  )
  const independent = [...eligible].filter((id) => !paired.has(id))
  const allowSeparate = style !== 'A' && !paired.has(other) && independent.length >= 2
  return clusters.filter(({ cluster_id: id }) => {
    if (!eligible.has(id) || id === other) return false
    return paired.has(id) ? style !== 'H' && availableArms.has(id) : allowSeparate
  })
}

// A positive offset always points away from the apex, even when the
// user picks the high-bp arm first. The command records absolute stations.
export function attachmentLocation(host, connected) {
  const origin = connected ? host.apex_bp : 0
  const sign = connected ? host.away_from_apex : 1
  const display = (bp) => (bp - origin) * sign
  const low = host.brace_min_bp ?? host.min_bp
  const high = host.brace_max_bp ?? host.max_bp
  return {
    display,
    station: (value) => origin + sign * value,
    min: display(sign > 0 ? low : high),
    max: display(sign > 0 ? high : low),
  }
}

// Keep the Join catalog unchanged. Only Brace knows how to pick curved faces.
export function braceCatalog(clusters) {
  return clusters.map((host) => {
    const surface = host.brace_surface
    if (!surface) return host
    const last = surface.stations.at(-1)
    return {
      ...host, eligible: true, reason: '', lattice_type: 'SQUARE', depth_step: 1,
      min_bp: 0, max_bp: last, midpoint_bp: Math.round(last / 2),
      faces: surface.sides.map((id) => ({ id, kind: 'side' })),
      curvedBrace: surface,
    }
  })
}
