/** Independent nonmodal status; completion replaces display only, never topology. */
import './corner_background.css'

export function initCornerBackground({ store, getDocId, revision, sync, headers,
  fetchImpl = (...args) => fetch(...args), intervalMs = 500 }) {
  let timer = null, controller = null, epoch = 0, known = null, disposed = false
  let current = null, assembly = false, toast = null
  const hasCorner = design => design?.feature_log?.some(f => f.op_kind === 'corner'
    || (f.op_kind === 'cluster-join' && ['corner', 'corner_t', 'end_to_side'].includes(f.params?.method)))
  function hide() { toast?.remove(); toast = null }
  function show(status, detail, retryable = false) {
    if (['validated', 'complete'].includes(status)) { hide(); return }
    if (toast?.dataset.stage === status && toast.dataset.retryable === String(retryable)
        && (!detail || toast.dataset.detail === detail)) return
    if (!toast) {
      const canvas = document.getElementById('canvas-area')
      if (!canvas) return
      toast = document.createElement('div')
      toast.className = 'corner-background-toast'
      toast.dataset.testid = 'corner-background-status'
      toast.setAttribute('role', 'status'); toast.setAttribute('aria-live', 'polite')
      canvas.append(toast)
    }
    toast.dataset.stage = status; toast.dataset.detail = detail || ''
    toast.dataset.retryable = String(retryable)
    toast.setAttribute('aria-busy', String(status !== 'issues'))
    toast.replaceChildren()
    if (status !== 'issues') {
      const spinner = document.createElement('span'); spinner.className = 'nadoc-spinner'
      spinner.setAttribute('aria-hidden', 'true'); toast.append(spinner)
      const label = document.createElement('span'); label.textContent = 'Calculating corners'
      toast.append(label)
    } else {
      const review = document.createElement('details'), heading = document.createElement('summary')
      heading.textContent = retryable ? 'Corner calculation failed' : 'Geometry review required'
      const explanation = document.createElement('p')
      explanation.textContent = detail || 'Corner validation did not complete.'
      heading.title = explanation.textContent
      review.append(heading, explanation); toast.append(review)
      if (retryable) {
        const retry = document.createElement('button'); retry.textContent = 'Retry'
        retry.className = 'btn'; retry.type = 'button'
        retry.onclick = () => { known = null; show('queued'); poll(true) }; toast.append(retry)
      }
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
      show(status.status, status.detail, status.retryable)
      window.dispatchEvent(new CustomEvent('nadoc:corner-validation', { detail: { ...status, atMs: performance.now() } }))
      if (!['validated', 'complete', 'issues'].includes(status.status)) schedule()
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
    show(next.cornerBackground?.status || 'queued', next.cornerBackground?.detail, next.cornerBackground?.retryable)
    schedule()
  }
  const unsubscribe = store.subscribe(changed)
  function reset() { epoch++; current = null; known = null; clearTimeout(timer); controller?.abort(); hide() }
  window.addEventListener('nadoc:document-reset', reset)
  return { poll, dispose() { disposed = true; reset(); unsubscribe(); window.removeEventListener('nadoc:document-reset', reset) } }
}
