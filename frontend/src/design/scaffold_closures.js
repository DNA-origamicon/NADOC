// Only explicit rings have a closure bond. Adjacent free ends may be a nick.
export function scaffoldClosures(design) {
  const sites = []
  for (const strand of design?.strands ?? []) {
    if (!strand.circular || strand.is_reference || strand.strand_type !== 'scaffold') continue
    const first = strand.domains?.[0], last = strand.domains?.at(-1)
    if (!first || !last) continue
    sites.push({
      helix: first.helix_id, direction: first.direction,
      from: last.end_bp, to: first.start_bp,
    })
  }
  return sites
}
