/** Independent nonmodal status; completion replaces display only, never topology. */
export function initCornerBackground({ store, getDocId, revision, sync, headers,
  fetchImpl = (...args) => fetch(...args), intervalMs = 500 }) {
  let timer = null, controller = null, epoch = 0, known = null, disposed = false
  let current = null, assembly = false, toast = null
  const hasCorner = design => design?.feature_log?.some(f => f.op_kind === 'corner')
  function hide() { toast?.remove(); toast = null }
  function show(status, detail) {
    if (status === 'validated') { hide(); return }
    if (toast?.dataset.stage === status && (!detail || toast.dataset.detail === detail)) return
    if (!toast) {
      toast = document.createElement('div')
      toast.className = 'toast toast--visible corner-background-toast'
      toast.dataset.testid = 'corner-background-status'
      toast.setAttribute('role', 'status'); toast.setAttribute('aria-live', 'polite')
      Object.assign(toast.style, { top: 'auto', bottom: '16px', display: 'flex', gap: '8px', alignItems: 'center' })
      document.body.append(toast)
    }
    toast.dataset.stage = status; toast.dataset.detail = detail || ''
    toast.replaceChildren()
    if (status !== 'issues') {
      const spinner = document.createElement('span'); spinner.className = 'nadoc-spinner'
      spinner.setAttribute('aria-hidden', 'true'); toast.append(spinner)
    }
    const label = document.createElement('span')
    label.textContent = status === 'issues' ? (detail || 'Corner geometry needs review.')
      : `${detail || (status === 'refining' ? 'Refining corner geometry…' : 'Checking corner geometry…')} You can keep editing; placement may change.`
    toast.append(label)
    if (status === 'issues') {
      const retry = document.createElement('button'); retry.textContent = 'Retry'
      retry.onclick = () => { known = null; poll(true) }; toast.append(retry)
    }
  }
  function previewActive() {
    const state = store.getState()
    return state.deformToolActive || state.translateRotateActive || state.nucleotideTransformActive
      || [...document.querySelectorAll('.tool-popup')].some(node => !node.hidden && getComputedStyle(node).display !== 'none')
  }
  function schedule() { clearTimeout(timer); if (!disposed) timer = setTimeout(() => poll(), intervalMs) }
  async function poll(retry = false) {
    const design = store.getState().currentDesign
    if (!hasCorner(design) || store.getState().assemblyActive) { hide(); return }
    const local = epoch, doc = getDocId(), rev = revision()
    controller?.abort(); controller = new AbortController()
    try {
      const query = new URLSearchParams({ expected_design_id: design.id })
      if (known) query.set('known_version', known)
      if (retry) query.set('retry', 'true')
      const response = await fetchImpl(`/api/design/corner-status?${query}`, { headers: headers(doc), signal: controller.signal })
      if (!response.ok) { if (local === epoch) schedule(); return }
      const packet = await response.json()
      if (disposed || local !== epoch || getDocId() !== doc || store.getState().currentDesign !== design
          || revision() !== rev || packet.source_revision !== rev) { if (local === epoch) schedule(); return }
      const status = packet.corner_background
      if (!status) { hide(); return }
      // A transient tool preview can share the committed document revision.
      // Keep its scene until the tool closes; do not consume this result version.
      if (packet.nucleotides && previewActive()) { schedule(); return }
      known = status.version
      if (packet.nucleotides) await sync(packet, { transient: true })
      if (local !== epoch || disposed) return
      show(status.status, status.detail)
      window.dispatchEvent(new CustomEvent('nadoc:corner-validation', { detail: { ...status, atMs: performance.now() } }))
      if (!['validated', 'issues'].includes(status.status)) schedule()
    } catch (error) {
      if (error.name !== 'AbortError' && local === epoch && !disposed) schedule()
    }
  }
  function changed(next) {
    if (next.currentDesign === current && !!next.assemblyActive === assembly) return
    assembly = !!next.assemblyActive
    current = next.currentDesign; epoch++; known = null
    clearTimeout(timer); controller?.abort()
    if (!hasCorner(current) || next.assemblyActive) { hide(); return }
    show(next.cornerBackground?.status || 'queued', next.cornerBackground?.detail)
    schedule()
  }
  const unsubscribe = store.subscribe(changed)
  function reset() { epoch++; current = null; known = null; clearTimeout(timer); controller?.abort(); hide() }
  window.addEventListener('nadoc:document-reset', reset)
  return { poll, dispose() { disposed = true; reset(); unsubscribe(); window.removeEventListener('nadoc:document-reset', reset) } }
}
