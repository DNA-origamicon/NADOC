export const HISTORY_WARNING = 'This part may load, but its history is not replayable and may result in errors.'

function badge() {
  const el = document.createElement('span')
  el.className = 'part-history-warning'
  el.textContent = '⚠'
  el.title = HISTORY_WARNING
  el.setAttribute('aria-label', HISTORY_WARNING)
  el.tabIndex = 0
  el.style.cssText = 'color:#d29922;margin-left:6px;flex-shrink:0;cursor:help'
  return el
}

/** Read-only support checks. No automatic replay, migration, or certification. */
export function initPartHistoryWarnings({ store, api }) {
  let generation = 0, previousDesign, previousAssembly, stopped = false
  let statuses = new Map()
  const sourceCache = new Map()
  const reset = () => { generation++; sourceCache.clear(); previousDesign = previousAssembly = undefined; partBadge.hidden = true; statuses.clear(); paint() }
  const heading = document.querySelector('#feature-log-panel [title="Select loadout"]')?.parentElement
    ?? document.getElementById('feature-log-panel-heading')
  const list = document.getElementById('assembly-instance-list')
  const partBadge = badge()
  partBadge.hidden = true
  heading?.append(partBadge)
  window.addEventListener('nadoc:document-reset', reset)
  function paint() {
    for (const row of list?.querySelectorAll('[data-instance-id]') ?? []) {
      row.querySelector('.part-history-warning')?.remove()
      if (statuses.get(row.dataset.instanceId)?.unsupported) row.append(badge())
    }
  }
  const observer = new MutationObserver(() => {
    // Only row rebuilds matter; badge mutations must not retrigger painting.
    if ([...(list?.querySelectorAll('[data-instance-id]') ?? [])].some(row =>
      !!row.querySelector('.part-history-warning') !== !!statuses.get(row.dataset.instanceId)?.unsupported)) paint()
  })
  if (list) observer.observe(list, { childList: true, subtree: true })
  async function update(state) {
    const design = state.assemblyActive ? null : state.currentDesign
    const assembly = state.assemblyActive ? state.currentAssembly : null
    if (design === previousDesign && assembly === previousAssembly) return
    previousDesign = design; previousAssembly = assembly
    const version = ++generation
    partBadge.hidden = true; statuses = new Map(); paint()
    if (design) {
      const result = await api.getPartHistorySupport().catch(() => null)
      if (!stopped && version === generation) partBadge.hidden = !result?.unsupported
    } else if (assembly) {
      // Sequential, deduplicated checks bound source reads even for large repeats.
      const sources = new Map(sourceCache)
      for (const instance of assembly.instances ?? []) {
        if (stopped || version !== generation) return
        const key = instance.geometrySourceKey ?? JSON.stringify(instance.source)
        let result = sources.get(key)
        if (!sources.has(key)) {
          result = await api.getPartHistorySupport(instance.id).catch(() => null)
          if (stopped || version !== generation) return
          sources.set(key, result)
          if (result) {
            if (sourceCache.size >= 128) sourceCache.delete(sourceCache.keys().next().value)
            sourceCache.set(key, result)
          }
        }
        if (stopped || version !== generation) return
        statuses.set(instance.id, result)
      }
      paint()
    }
  }
  const unsubscribe = store.subscribe(state => { void update(state) })
  void update(store.getState())
  return { dispose() { stopped = true; generation++; unsubscribe?.(); observer.disconnect(); window.removeEventListener('nadoc:document-reset', reset); partBadge.remove(); statuses.clear(); sourceCache.clear(); paint() } }
}
