/** Residual interface in the Join definitions figure. Preview only. */
export const residualColor = 0x7141ad

// The contacting crossbar spans the staple cuts. Each core tip extends from
// its scaffold return to its staple port. Never color an entire through arm.
export function residualWindows(topology, bridges) {
  const windows = new Map()
  const shortIds = new Set(bridges.filter(b => b.role === 'short').map(b => b.id))
  function include(id, bp) {
    const [lo, hi] = windows.get(id) ?? [bp, bp]
    windows.set(id, [Math.min(lo, bp), Math.max(hi, bp)])
  }
  for (const link of topology.forced_ligations ?? []) {
    if (!link.id?.startsWith('phase-zero-') && !link.phase_join_steps && !shortIds.has(link.id)) continue
    include(link.three_prime_helix_id, link.three_prime_bp)
    include(link.five_prime_helix_id, link.five_prime_bp)
  }
  for (const xo of topology.crossovers ?? []) {
    if (xo.process_id !== 'phase_join_return') continue
    for (const half of [xo.half_a, xo.half_b]) include(half.helix_id, half.index)
  }
  return windows
}
