/** Increasing-bp attachment axis; independent of the strand's 5′→3′ direction. */
export function overhangPatternAxis(design, ids) {
  const axes = ids.map(id => {
    const overhang = design.overhangs?.find(o => o.id === id)
    const strand = design.strands?.find(s => s.id === overhang?.strand_id)
    const index = strand?.domains.findIndex(d => d.overhang_id === id)
    if (index !== 0 && index !== strand?.domains.length - 1) return null
    const anchor = strand.domains[index === 0 ? 1 : index - 1]
    const helix = design.helices?.find(h => h.id === anchor?.helix_id)
    if (!helix) return null
    const v = ['x', 'y', 'z'].map(k => helix.axis_end[k] - helix.axis_start[k])
    const length = Math.hypot(...v)
    return length > 0 ? v.map(x => x / length) : null
  })
  if (!axes.length || axes.some(a => !a)) return null
  const first = axes[0]
  if (axes.some(a => Math.abs(a.reduce((sum, x, i) => sum + x * first[i], 0)) < 1 - 1e-6)) return null
  const preset = ['X', 'Y', 'Z'].find((_, i) => first[i] > 1 - 1e-6)
  return { direction: preset ?? 'Custom', vector: first }
}
