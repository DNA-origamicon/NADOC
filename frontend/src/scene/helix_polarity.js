/** Recorded scaffold traversal is authoritative; never infer polarity from position. */
export function scaffoldPolarityLookup(design) {
  const helices = new Map((design?.helices ?? []).map(h => [h.id, h]))
  const domains = new Map()
  for (const strand of design?.strands ?? []) {
    if (strand.strand_type !== 'scaffold') continue
    for (const d of strand.domains ?? []) {
      if (!domains.has(d.helix_id)) domains.set(d.helix_id, [])
      domains.get(d.helix_id).push(d)
    }
  }
  return (id, lo = -Infinity, hi = Infinity) => {
    const ds = domains.get(id)
    const values = ds ? ds.filter(d => Math.max(d.start_bp, d.end_bp) >= lo && Math.min(d.start_bp, d.end_bp) <= hi).map(d => d.direction)
      : [helices.get(id)?.direction]
    const unique = new Set(values)
    const value = unique.size === 1 ? values[0] : null
    return value === 'FORWARD' || value === 'REVERSE' ? value : 'unknown'
  }
}
