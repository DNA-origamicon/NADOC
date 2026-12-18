/** Independent nonmodal status; completion replaces display only, never topology. */
import { showToast } from './toast.js'

export function initCornerBackground({ store, getDocId, revision, sync, headers,
  fetchImpl = (...args) => fetch(...args), intervalMs = 500 }) {
  let timer = null, controller = null, epoch = 0, known = null, disposed = false
  let current = null, assembly = false, finding = null
  const hasDeferredGeometry = design => !design?.atomistic_reference && (
    design?.extensions?.some(e => e.sequence) || design?.feature_log?.some(f => f.op_kind === 'corner'
    || (f.op_kind === 'cluster-join' && ['corner', 'corner_t', 'end_to_side'].includes(f.params?.method))))
  // An old finding stays readable until dismissed. Retire its Retry action
  // as soon as it stops referring to the active calculation.
  function retireFinding() {
    finding?.controller.abort()
    finding = null
  }
  function show(status, detail, retryable = false) {
    if (status !== 'issues') { retireFinding(); return }
    if (finding && finding.retryable === retryable && finding.detail === detail) return
    retireFinding()
    finding = { retryable, detail, controller: new AbortController() }
    showToast(retryable ? 'Geometry calculation failed' : 'Geometry review required', {
      severity: retryable ? 'error' : 'warning',
      detail: detail || 'Geometry processing did not complete.',
      testId: 'corner-background-status',
      action: retryable ? {
        label: 'Retry', signal: finding.controller.signal,
        onClick: () => { known = null; retireFinding(); poll(true) },
      } : undefined,
    })
  }
  function previewActive() {
    const state = store.getState()
    return state.deformToolActive || state.translateRotateActive || state.nucleotideTransformActive
      || [...document.querySelectorAll('.tool-popup')].some(node => !node.hidden && getComputedStyle(node).display !== 'none')
  }
  function schedule() { clearTimeout(timer); if (!disposed) timer = setTimeout(() => poll(), intervalMs) }
  async function poll(retry = false) {
    const design = store.getState().currentDesign
    if (!hasDeferredGeometry(design) || store.getState().assemblyActive) { retireFinding(); return }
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
      if (!status) { retireFinding(); return }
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
    if (!hasDeferredGeometry(current) || next.assemblyActive) { retireFinding(); return }
    show(next.cornerBackground?.status || 'queued', next.cornerBackground?.detail, next.cornerBackground?.retryable)
    schedule()
  }
  const unsubscribe = store.subscribe(changed)
  function reset() { epoch++; current = null; known = null; clearTimeout(timer); controller?.abort(); retireFinding() }
  window.addEventListener('nadoc:document-reset', reset)
  return { poll, dispose() { disposed = true; reset(); unsubscribe(); window.removeEventListener('nadoc:document-reset', reset) } }
}
