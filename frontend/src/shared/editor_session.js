// A document id survives reloads and may be reused for another part. Give
// editors a narrower lifetime, shared only by launches from this viewport.
export function initEditorHost({ broadcast, getDocId, store }) {
  let generation = 0
  let release
  function end() {
    const session = window.nadocEditorSession
    if (!session) return
    delete window.nadocEditorSession
    release?.()
    broadcast.emit('editor-session-ended', { session })
  }
  function open(newTab = false) {
    const doc = getDocId()
    if (!window.nadocEditorSession) {
      window.nadocEditorSession = `${broadcast.tabId}-${++generation}`
      // Desktop opens an independent window with no opener. A Web Lock
      // also disappears on renderer death, even if pagehide never runs.
      if (navigator.locks) {
        const lifetime = new Promise(resolve => { release = resolve })
        navigator.locks.request(window.nadocEditorSession, () => lifetime)
      }
    }
    const session = window.nadocEditorSession
    const params = new URLSearchParams({ doc: doc ?? '__default__', parent: session })
    const name = newTab ? Date.now() : doc ?? '__default__'
    window.open(`/cadnano-editor.html?${params}`, `nadoc-editor-${name}`)
  }
  const unsubscribe = store.subscribe((state, previous) => {
    if (state.currentDesign?.id !== previous?.currentDesign?.id || state.assemblyActive !== previous?.assemblyActive) end()
  })
  window.addEventListener('pagehide', end)
  window.addEventListener('nadoc:document-reset', end)
  return {
    open, end,
    dispose() {
      end()
      unsubscribe()
      window.removeEventListener('pagehide', end)
      window.removeEventListener('nadoc:document-reset', end)
    },
  }
}

export function initEditorSession({ broadcast, parent, onEnd }) {
  const detached = parent && !window.opener && navigator.locks
  let ended = false
  function end() {
    if (!parent) return false
    if (!ended) {
      ended = true
      dispose()
      onEnd()
    }
    return true
  }
  async function ready() {
    if (!detached) return check()
    const { held } = await navigator.locks.query()
    if (!held.some(lock => lock.name === parent)) { end(); return false }
    navigator.locks.request(parent, end)
    return !ended
  }
  function check() {
    if (!parent) return true
    if (detached) return !ended
    // Covers missed broadcasts, browser session restore and cross-origin navigation.
    try {
      if (!window.opener?.closed && window.opener?.nadocEditorSession === parent) return !ended
    } catch { /* opener is no longer accessible */ }
    end()
    return false
  }
  function dispose() {
    unsubscribe?.()
    window.removeEventListener('pageshow', check)
    window.removeEventListener('focus', check)
    document.removeEventListener('visibilitychange', check)
  }
  const unsubscribe = parent && broadcast.onMessage(data => {
    if (data.type === 'editor-session-ended' && data.session === parent) end()
  })
  if (parent) {
    window.addEventListener('pageshow', check)
    window.addEventListener('focus', check)
    document.addEventListener('visibilitychange', check)
  }
  return { ready, check, end, dispose }
}
