import { waitForPartRefresh } from './part_refresh_ownership.js'
/** Server invalidations also reach other browsers and headless/API writers. */
export function initPartSync({ getDocId, getDesignId, getRevision, resetRevision, refresh,
  onError = console.warn, EventSourceClass = globalThis.EventSource }) {
  if (!EventSourceClass) return { dispose() {} }
  let stream = null, doc = null, owner = null, pending = null, running = false, disposed = false, retryTimer = null
  async function drain() {
    if (running || disposed) return
    running = true
    let receipt = null
    const requestedDoc = doc
    try {
      while (pending && !disposed) {
        receipt = pending
        pending = null
        if (receipt.design_id !== getDesignId()) continue
        await waitForPartRefresh(requestedDoc, receipt.design_id)
        if (disposed || requestedDoc !== doc || receipt.design_id !== getDesignId()) return
        const changedOwner = (owner !== null && owner !== receipt.owner_id)
          || (owner === null && receipt.revision < (getRevision() ?? -1))
        owner = receipt.owner_id
        if (changedOwner) resetRevision()
        if (!receipt.retry && !changedOwner && receipt.revision <= (getRevision() ?? -1)) continue
        if (await refresh() === null) throw new Error('Shared part refresh did not complete')
      }
    } catch (error) {
      onError(error)
      if (!disposed && requestedDoc === doc) {
        pending = { ...(pending ?? receipt), retry: true }
        clearTimeout(retryTimer)
        retryTimer = setTimeout(drain, 1000)
      }
    }
    finally { running = false }
  }
  function connect() {
    const next = getDocId() ?? '__default__'
    if (disposed || (stream && next === doc)) return
    stream?.close()
    clearTimeout(retryTimer)
    doc = next
    owner = null
    pending = null
    stream = new EventSourceClass(`/api/documents/${encodeURIComponent(doc)}/part-events`)
    stream.onmessage = event => {
      if (disposed || next !== (getDocId() ?? '__default__')) return
      const receipt = JSON.parse(event.data)
      if (!receipt) return
      pending = { ...receipt, retry: pending?.retry === true }
      // Let the originating mutation response arrive before fetching it again.
      setTimeout(drain, 150)
    }
  }
  connect()
  const timer = setInterval(connect, 500)
  return { dispose() { disposed = true; clearInterval(timer); clearTimeout(retryTimer); stream?.close(); pending = null } }
}
