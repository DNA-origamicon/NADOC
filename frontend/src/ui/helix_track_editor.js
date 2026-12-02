/**
 * Helix track row for the Properties panel: shortens a helix track through the
 * recorded `helix-trim` feature. "Fit to strands" fills the occupied range
 * (strand domains, loops/skips, crossover and ligation sites); the server
 * refuses any range that would cut occupied bp.
 */

/** Lowest and highest occupied bp on a helix, or null for an empty track (mirrors the backend check). */
export function occupiedRange(design, helixId) {
  const sites = []
  for (const strand of design?.strands ?? []) {
    for (const d of strand.domains ?? []) if (d.helix_id === helixId) sites.push(d.start_bp, d.end_bp)
  }
  const helix = design?.helices?.find(h => h.id === helixId)
  for (const mark of helix?.loop_skips ?? []) sites.push(mark.bp_index)
  for (const x of design?.crossovers ?? []) {
    for (const half of [x.half_a, x.half_b]) if (half?.helix_id === helixId) sites.push(half.index)
  }
  for (const f of design?.forced_ligations ?? []) {
    if (f.three_prime_helix_id === helixId) sites.push(f.three_prime_bp)
    if (f.five_prime_helix_id === helixId) sites.push(f.five_prime_bp)
  }
  return sites.length ? [Math.min(...sites), Math.max(...sites)] : null
}

export function helixTrackRowHtml(helix) {
  const lo = helix.bp_start ?? 0
  const hi = lo + helix.length_bp - 1
  const field = (id, value, label) => `<input id="${id}" type="number" step="1" min="${lo}" max="${hi}"
          value="${value}" aria-label="${label}" style="width:5em">`
  return `<div class="prop-row helix-track-row">
        <span class="prop-label">track</span>
        ${field('helix-trim-lo', lo, 'First bp of the trimmed track')} –
        ${field('helix-trim-hi', hi, 'Last bp of the trimmed track')}
        <button id="helix-trim-fit-btn" type="button" title="Fill in the occupied bp range">Fit to strands</button>
        <button id="helix-trim-btn" type="button">Trim</button>
      </div>`
}

/** Wire the row; resolves the API result (null on refusal, reported via onError). */
export function bindHelixTrackEditor(root, { helixId, design, api, onError }) {
  const loInput = root.querySelector('#helix-trim-lo')
  const hiInput = root.querySelector('#helix-trim-hi')
  const fit = root.querySelector('#helix-trim-fit-btn')
  const button = root.querySelector('#helix-trim-btn')
  if (!loInput || !hiInput || !button) return null
  const occupied = occupiedRange(design, helixId)
  if (fit) {
    fit.disabled = occupied === null
    fit.addEventListener('click', () => {
      if (!occupied) return
      ;[loInput.value, hiInput.value] = occupied.map(String)
    })
  }
  async function commit() {
    const lo = Number.parseInt(loInput.value, 10)
    const hi = Number.parseInt(hiInput.value, 10)
    if (!Number.isInteger(lo) || !Number.isInteger(hi)) {
      onError?.('Enter whole bp numbers for both ends of the track.')
      return null
    }
    const result = await api.trimHelix(helixId, lo, hi)
    if (!result) onError?.()
    return result
  }
  button.addEventListener('click', () => { void commit() })
  return { commit }
}
