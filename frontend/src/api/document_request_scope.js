/** Retire display reads on document reset, without interrupting saves or jobs. */
export function createDocumentRequestScope(window = globalThis.window) {
  let generation = 0
  const reads = new Set()
  const displays = new Set()
  const reset = () => {
    generation++
    for (const retire of displays) retire()
    displays.clear()
    for (const controller of reads) controller.abort(new DOMException('Document closed or replaced', 'AbortError'))
    reads.clear()
  }
  window?.addEventListener('nadoc:document-reset', reset)
  return {
    reset,
    capture: () => generation,
    isCurrent: version => version === generation,
    track(controller) { reads.add(controller); return () => reads.delete(controller) },
    trackDisplay(retire) { displays.add(retire); return () => displays.delete(retire) },
    dispose() { reset(); window?.removeEventListener('nadoc:document-reset', reset) },
  }
}
