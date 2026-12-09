/** Shared wording for geometry-aware, explicitly qualified oxDNA VRAM forecasts. */
export function oxdnaVramRows(estimate) {
  if (!estimate?.available) return [['VRAM requirement', estimate?.reason || 'Not measured for this oxDNA package']]
  if (estimate.scope === 'cpu') return [['VRAM requirement', 'None — CPU-only protocol']]
  const rows = [
    ['Estimated VRAM', `${(estimate.estimated_peak_mib / 1024).toFixed(2)} GiB (upstream CUDA reference)`],
    ['VRAM planning allowance', `${(estimate.planning_mib / 1024).toFixed(2)} GiB (includes headroom)`],
  ]
  if (estimate.conditions_measured === false) rows.push(['Conditions', 'Allocation model extrapolated beyond measured temperature/salt combinations'])
  if (estimate.within_particle_range === false) rows.push(['Calibration range', 'Extrapolated beyond 512–32,768 particles'])
  return rows
}

export function oxdnaVramText(estimate) {
  const rows = oxdnaVramRows(estimate).map(([k,v]) => `${k}: ${v}`).join('\n')
  return rows + (estimate?.available && estimate.scope !== 'cpu'
    ? '\nInitial-configuration estimate; calibrated on RTX 3080 Ti. Target build, driver and later allocation growth may differ.' : '')
}

/** Mount a read-only forecast, discarding responses from a previous wizard/job. */
export function initOxdnaVramPreview({ mount, fetchPreview, getShape }) {
  let request = 0
  return {
    async refresh() {
      const current = ++request
      mount.textContent = 'Estimating oxDNA VRAM…'
      try {
        const result = await fetchPreview(getShape())
        if (current === request) mount.textContent = oxdnaVramText(result)
      } catch (error) {
        if (current === request) mount.textContent = `VRAM estimate unavailable: ${error.message || error}`
      }
    },
    dispose() { request++ },
  }
}
