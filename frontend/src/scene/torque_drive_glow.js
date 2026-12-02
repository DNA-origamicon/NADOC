import { initAnchorGlow, resolveAnchorEntries } from './anchor_glow.js'

/** Highlight only explicitly selected driven sites; empty means no visual overlay. */
export function resolveTorqueDriveEntries(refs, entries, design) {
  return resolveAnchorEntries(refs, entries, design)
}

export function initTorqueDriveGlow({ designRenderer, store }) {
  let enabled = false, visible = true, engine = 'oxdna'
  let selection = { anchors: [], highlighted: [], glow: true }
  const glow = initAnchorGlow({ store,
    designRenderer: {
      getBackboneEntries: () => designRenderer.getBackboneEntries(),
      setAnchorGlow: entries => designRenderer.setTorqueDriveGlow(entries),
      clearAnchorGlow: () => designRenderer.clearTorqueDriveGlow(),
    },
    resolveEntries: resolveTorqueDriveEntries,
  })
  function refresh() {
    if (enabled && visible && engine === 'oxdna' && selection.anchors?.length
        && selection.highlighted?.length) glow.setAnchors(selection.highlighted)
    else glow.clear()
  }
  window.addEventListener('nadoc:anchors-change', ({ detail }) => {
    if (detail.engine === 'oxdna-drive') selection = detail
    else return
    refresh()
  })
  window.addEventListener('nadoc:torque-display', ({ detail }) => {
    enabled = detail.enabled && detail.visible !== false
    refresh()
  })
  window.addEventListener('nadoc:simulation-engine', ({ detail }) => { engine = detail.engine; refresh() })
  window.addEventListener('nadoc:left-tab-change', ({ detail }) => {
    if (detail?.navigationOnly) return
    visible = detail?.activeTab === 'dynamics'
    refresh()
  })
  return { clear() { enabled = false; glow.clear() } }
}
