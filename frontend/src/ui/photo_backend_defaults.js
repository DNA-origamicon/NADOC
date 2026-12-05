/** Resolve new profile defaults on the rendering host, without changing saved
 * choices or choices made while the asynchronous device check is running.
 * No device work until Appearance calls start(); exit cancels the probe. */
export function initPhotoBackendDefaults({ mode, saved = {}, defaults, changed, root = document, fetcher = fetch }) {
  const fields = [
    ['pathTracePreviewBackend', 'photo-trace-preview-backend', 'setPathTracePreviewBackend'],
    ['pathTraceExportBackend', 'photo-trace-backend', 'setPathTraceExportBackend'],
  ]
  const touched = new Set(fields.filter(([key]) => saved[key] != null).map(([key]) => key))
  const initial = { ...mode.getSettings() }
  let controller = null, pending = null, finished = false, disposed = false
  const onChange = event => {
    for (const [key, id] of fields) if (event.target.id === id || event.target.id?.startsWith('photo-profile-')) touched.add(key)
  }
  root.addEventListener('change', onChange)
  root.addEventListener('click', onChange)
  function start() {
    if (disposed || finished || mode.isActive?.() === false) return Promise.resolve()
    if (pending) return pending
    const own = controller = new AbortController()
    pending = (async () => {
      try {
        const response = await fetcher('/api/render/optix/capabilities?verify=true', { signal: own.signal })
        if (own.signal.aborted) return
        if (!response.ok) return
        const result = await response.json()
        if (own.signal.aborted) return
        finished = true
        if (!result.installed || !result.gpu_verified || own.signal.aborted) return
        for (const [key, , setter] of fields) {
          defaults[key] = 'optix'
          if (!touched.has(key) && mode.getSettings()[key] === initial[key]) mode[setter]?.('optix')
        }
        changed()
      } catch { /* Keep WebGL if probing fails; a later activation can retry. */ }
      finally { if (controller === own) { controller = null; pending = null } }
    })()
    return pending
  }
  function stop() { controller?.abort(); controller = null; pending = null }
  return { start, stop, get ready() { return pending ?? Promise.resolve() }, dispose() { disposed = true; stop(); root.removeEventListener('change', onChange); root.removeEventListener('click', onChange) } }
}
