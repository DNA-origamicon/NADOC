/** Per-pane source controls. Source choices never mutate the editor document. */
export function mountMultiViewSelection({ document, row, panel, index, label = 'Panel', store, source, onChange, onError }) {
  let disposed = false, generation = 0
  const controls = document.createElement('span'); controls.className = 'mv-source-controls'
  const select = (kind, title) => {
    const node = document.createElement('select'); node.className = `mv-${kind}`
    node.title = `${label} ${index + 1} ${title}`; node.setAttribute('aria-label', node.title)
    controls.append(node); return node
  }
  const option = (node, value, label) => {
    const entry = document.createElement('option'); entry.value = value; entry.textContent = label; node.append(entry)
  }
  const instance = select('source', 'feature log source')
  const loadout = select('loadout', 'loadout')
  const history = select('history', 'feature log position')
  row.append(controls)
  async function refresh() {
    const mine = ++generation
    const state = store.getState()
    instance.replaceChildren()
    option(instance, '', state.assemblyActive ? 'Assembly feature log' : 'Part feature log')
    if (state.assemblyActive) for (const item of state.currentAssembly?.instances ?? []) option(instance, item.id, item.name || item.id)
    if (panel.instanceId && ![...instance.options].some(item => item.value === panel.instanceId)) option(instance, panel.instanceId, 'Instance unavailable')
    instance.value = panel.instanceId || ''
    instance.hidden = !state.assemblyActive
    loadout.disabled = history.disabled = true
    const result = await source.options(panel)
    if (disposed || mine !== generation) return
    if (!result) throw new Error('Could not load comparison feature log')
    loadout.replaceChildren(); option(loadout, '', 'Current loadout')
    for (const item of result.loadouts) option(loadout, item.id, item.name)
    loadout.value = panel.loadoutId || ''
    history.replaceChildren()
    option(history, '', 'Current state'); option(history, '-1', 'Latest feature'); option(history, '-2', 'Before first feature')
    for (const item of result.features) option(history, String(item.position), `${item.position + 1}: ${item.label}`)
    history.value = panel.position == null ? '' : String(panel.position)
    // Missing selections must not masquerade as a different valid state.
    for (const [node, value] of [[loadout, panel.loadoutId], [history, panel.position]]) {
      if (value != null && value !== '' && node.value !== String(value)) {
        option(node, String(value), 'Selection unavailable'); node.value = String(value)
      }
    }
    loadout.disabled = !result.loadouts.length
    history.disabled = false
  }
  instance.addEventListener('change', () => {
    panel.instanceId = instance.value; panel.loadoutId = ''; panel.position = null
    void refresh().catch(onError); onChange()
  })
  loadout.addEventListener('change', () => {
    panel.loadoutId = loadout.value; panel.position = null
    void refresh().catch(onError); onChange()
  })
  history.addEventListener('change', () => { panel.position = history.value === '' ? null : Number(history.value); onChange() })
  void refresh().catch(onError)
  return { refresh, dispose() { disposed = true; generation++ } }
}
