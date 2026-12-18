import { waitForPartRefresh } from './part_refresh_ownership.js'

// A large authoring response may still be encoding the geometry when its
// server notification arrives. Only wait for the exact anticipated revision.
const pendingResponses = new Map()
const responseKey = (doc, design, revision) => JSON.stringify([doc ?? '__default__', design, revision])

export function expectPartResponse(doc, design, revision) {
  const key = responseKey(doc, design, revision)
  let release
  const done = new Promise(resolve => { release = resolve })
  // The fit itself can take seconds. Start the recovery timeout only when
  // the server acknowledges the mutation and a second fetch is imminent.
  let timeout
  function wait() {
    timeout ??= setTimeout(finish, 3000)
    return done
  }
  pendingResponses.set(key, wait)
  function finish() {
    clearTimeout(timeout)
    if (pendingResponses.get(key) === wait) pendingResponses.delete(key)
    release()
  }
  return finish
}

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
        // A tab can switch parts without changing its document stream.
        // Only compare owner identities for the same part.
        const changedOwner = owner?.design_id === receipt.design_id
          ? owner.owner_id !== receipt.owner_id
          : receipt.revision < (getRevision() ?? -1)
        owner = receipt
        if (changedOwner) resetRevision()
        if (!receipt.retry && !changedOwner && receipt.revision <= (getRevision() ?? -1)) continue
        const response = pendingResponses.get(responseKey(doc, receipt.design_id, receipt.revision))
        if (response && !changedOwner && !receipt.retry) {
          await response()
          if (disposed || requestedDoc !== doc || receipt.design_id !== getDesignId()) continue
          if (receipt.revision <= (getRevision() ?? -1)) continue
        }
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
