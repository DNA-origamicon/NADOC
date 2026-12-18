// Highlight Undefined Bases — flags nucleotides whose assigned sequence is
// missing ('N') or whose whole strand has no sequence, painting them via the
// design renderer's undefined-highlight overlay. Lifted verbatim from main.js
// (the "Highlight Undefined Bases toggle" region) during the main.js carve-up.
//
// Two consumers share the on/off flag: this module owns the View-menu button +
// the design-change subscriber; the View-tool-buttons row (#41) flips the flag
// via the factory's isOn/setOn/refresh, and the scaffold-assign modal (#56)
// re-runs refresh after assigning a scaffold sequence.

/**
 * Pure core: given a design and the renderer's backbone entries, return the
 * subset of entries that should be highlighted as "undefined":
 *   - every nucleotide of a strand that has no sequence at all, OR
 *   - a nucleotide whose assigned character is 'N' (loop/skip-aware).
 *
 * @param {object} currentDesign  design with `helices` + `strands`
 * @param {Array}  backboneEntries  `designRenderer.getBackboneEntries()`
 * @returns {Array} the entries to highlight (possibly empty)
 */
export function computeUndefinedEntries(currentDesign, backboneEntries, inserts = []) {
  if (!currentDesign) return []

  // Build loop/skip map: "helixId:bp" → delta
  const lsMap = new Map()
  for (const helix of currentDesign.helices ?? []) {
    for (const ls of helix.loop_skips ?? []) {
      lsMap.set(`${helix.id}:${ls.bp_index}`, ls.delta)
    }
  }

  // A helix position alone would also light up its fully defined partner.
  const missing = new Set()
  const positions = new Map()
  for (const strand of currentDesign.strands ?? []) {
    if (!strand.sequence) {
      missing.add(strand.id)
      continue
    }
    const sequence = strand.sequence.toUpperCase()
    let index = 0
    for (const domain of strand.domains ?? []) {
      const step = domain.end_bp >= domain.start_bp ? 1 : -1
      const tip = domain.overhang_id != null || domain.binds_overhang_id != null
      for (let bp = domain.start_bp; bp !== domain.end_bp + step; bp += step) {
        const delta = tip ? 0 : lsMap.get(`${domain.helix_id}:${bp}`) ?? 0
        if (delta < 0) continue
        const loops = (strand.loops ?? []).reduce((sum, loop) =>
          loop.helix_id === domain.helix_id && loop.bp_index === bp &&
          loop.direction === domain.direction ? sum + loop.length : sum, 0)
        for (let k = 0; k <= delta + loops; k++) {
          const char = sequence[index++]
          if (char && char !== 'N') continue
          const key = `${strand.id}:${domain.helix_id}:${bp}`
          if (!positions.has(key)) positions.set(key, [])
          positions.get(key).push({
            direction: domain.direction, copy: k <= delta ? k : 0,
            loop: Math.max(0, k - delta),
          })
        }
      }
    }
  }

  const entries = backboneEntries.filter(({ nuc }) => {
    if (!nuc) return false
    if (missing.has(nuc.strand_id)) return true
    const matches = positions.get(`${nuc.strand_id}:${nuc.helix_id}:${nuc.bp_index}`)
    return matches?.some(m => (!nuc.direction || m.direction === nuc.direction) &&
      m.loop === (nuc.loop_order ?? 0) && (m.loop || nuc.copy_k == null || m.copy === nuc.copy_k))
  })
  if (inserts.length) {
    // Insert bindings carry the junction ID and 5′→3′ index in the
    // bp_index and direction fields, even on reversed crossover arcs.
    const junctions = new Map()
    for (const list of [currentDesign.crossovers, currentDesign.forced_ligations]) {
      for (const junction of list ?? []) {
        if (junction.extra_bases) junctions.set(junction.id, junction.extra_bases)
      }
    }
    for (const entry of inserts) {
      const { bp_index, direction } = entry.nuc
      if (junctions.get(bp_index)?.[direction]?.toUpperCase() === 'N') entries.push(entry)
    }
  }
  return entries
}

/**
 * Factory owning the undefined-highlight on/off state, the View-menu toggle
 * button, and the design-change re-highlight subscriber.
 *
 * @returns {{ isOn: () => boolean, setOn: (v: boolean) => void, refresh: () => void }}
 */
export function initUndefinedHighlight({ store, designRenderer, setMenuToggle }) {
  let _on = false

  function refresh() {
    const { currentDesign } = store.getState()
    if (!currentDesign) { designRenderer.clearUndefinedHighlight(); return }
    const entries = computeUndefinedEntries(currentDesign, designRenderer.getBackboneEntries(), designRenderer.getInsertEntries?.())
    if (entries.length > 0) {
      designRenderer.setUndefinedHighlight(entries)
    } else {
      designRenderer.clearUndefinedHighlight()
    }
  }

  document.getElementById('menu-view-undefined-bases')?.addEventListener('click', () => {
    _on = !_on
    setMenuToggle('menu-view-undefined-bases', _on)
    if (_on) {
      refresh()
    } else {
      designRenderer.clearUndefinedHighlight()
    }
  })

  // Geometry can arrive after the sequence edit and replace every mesh.
  designRenderer.subscribeBackboneRebuild?.(() => {
    if (_on) refresh()
  })

  // Refresh undefined highlight whenever the design changes (if toggle is on).
  store.subscribe((newState, prevState) => {
    if (_on && newState.currentDesign !== prevState.currentDesign) {
      refresh()
    }
  })

  return {
    isOn: () => _on,
    setOn: (v) => { _on = v },
    refresh,
  }
}
