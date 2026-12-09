import { getDocId } from '../shared/doc_id.js'
import { nadocBroadcast } from '../shared/broadcast.js'
import { partDraftStorage, nativeContent } from './assembly_part_drafts.js'

/** Assembly-owned updates; closing a tab needs no network request in that tab. */
export function initAssemblyPartUpdates({ api, store, refresh, showToast, storage = partDraftStorage, broadcast = nadocBroadcast }) {
  const editors = new Map()
  let busy = false, disposed = false, scan = 0
  let detected = null, watched = null
  const button = document.createElement('button')
  button.id = 'assembly-update-all-parts'; button.type = 'button'
  button.textContent = 'Update all parts'
  button.style.cssText = 'position:absolute;top:12px;left:50%;transform:translateX(-50%);z-index:20;padding:5px 10px;border:1px solid #64748b;border-radius:4px;background:#202b3b;color:#eee;font-size:12px;cursor:pointer'
  ;(document.getElementById('canvas-area') ?? document.body).append(button)
  const active = () => store.getState().assemblyActive && !store.getState().assemblyEditContext
  const render = () => { button.hidden = !active() || !detected?.pending || detected.doc !== getDocId() || detected.id !== store.getState().currentAssembly?.id; button.disabled = busy; button.textContent = busy ? 'Updating parts…' : 'Update all parts' }
  async function detectChanges() {
    const generation = ++scan, doc = getDocId(), assembly = store.getState().currentAssembly
    if (!active() || !assembly) { detected = null; render(); return }
    try {
      const records = await storage.list()
      if (disposed || generation !== scan) return
      const ids = new Set((assembly.instances ?? []).map(instance => instance.id))
      detected = { doc, id: assembly.id, pending: records.some(draft => draft.assemblyDoc === doc
        && draft.assemblyId === assembly.id && ids.has(draft.instanceId) && draft.content !== draft.baseContent) }
    } catch { if (generation === scan) detected = null }
    if (!disposed) render()
  }
  function watch() {
    render()
    const state = store.getState()
    if (watched?.doc === getDocId() && watched?.assembly === state.currentAssembly && watched?.active === active()) return
    watched = { doc: getDocId(), assembly: state.currentAssembly, active: active() }
    void detectChanges()
  }
  const unsubscribe = store.subscribe(watch)
  const unsubscribeBroadcast = broadcast.onMessage?.(data => {
    if ((data.type === 'part-draft-changed' && data.assemblyDoc === getDocId())
        || (data.type === 'part-draft-applied' && data.docId === getDocId())) void detectChanges()
  })
  window.addEventListener('focus', detectChanges)
  watch()
  function receive(event) {
    const data = event.data
    if (event.origin !== location.origin || data?.type !== 'nadoc-part-editor' || data.assemblyDoc !== getDocId() || !event.source) return
    editors.set(data.key, event.source)
    void detectChanges()
  }
  window.addEventListener('message', receive)
  broadcast.emit('part-editors-request')

  async function update(keys = null) {
    if (busy || !active()) return
    busy = true; render()
    const assemblyId = store.getState().currentAssembly?.id, assemblyDoc = getDocId()
    const updated = []
    try {
      const records = await storage.list()
      for (const draft of records) {
        if (draft.assemblyDoc !== assemblyDoc || draft.assemblyId !== assemblyId || (keys && !keys.includes(draft.key)) || draft.content === draft.baseContent) continue
        if (!active() || getDocId() !== assemblyDoc || store.getState().currentAssembly?.id !== assemblyId) break
        const result = await api._request('PATCH', '/assembly/source-updates', {
          instance_ids: [draft.instanceId], content: draft.content,
          expected_content: draft.baseContent, expected_assembly_id: assemblyId,
        }, { docId: assemblyDoc, suppressBusy: true })
        if (!result) throw new Error(`Could not update ${draft.name}. The draft is retained; check for conflicting source edits and retry.`)
        updated.push(draft.instanceId)
        await storage.change(draft.key, current => current && ({ ...current, baseContent: draft.content }))
        broadcast.emit('part-draft-applied', { instanceId: draft.instanceId, assemblyId })
      }
      if (updated.length && active() && getDocId() === assemblyDoc && store.getState().currentAssembly?.id === assemblyId) {
        refresh.requestRefresh(updated, 'Update all parts')
        await refresh.flush()
      }
    } catch (error) {
      showToast(error.message, { severity: 'error' })
      if (updated.length && active() && getDocId() === assemblyDoc && store.getState().currentAssembly?.id === assemblyId) { refresh.requestRefresh(updated); await refresh.flush() }
    } finally { busy = false; if (!disposed) await detectChanges() }
  }
  button.onclick = () => update()
  // Window.closed survives reloads of the child and does not confuse a hidden or
  // throttled background tab with a closed one. Pending drafts survive both tabs.
  const timer = setInterval(async () => {
    if (busy || !active()) return
    const closed = [...editors].filter(([, editor]) => editor.closed)
    if (!closed.length) return
    await update(closed.map(([key]) => key))
    for (const [key, editor] of closed) if (editors.get(key) === editor) editors.delete(key) // errors remain manually retryable
  }, 1000)
  return { update, dispose() { disposed = true; clearInterval(timer); unsubscribe?.(); unsubscribeBroadcast?.(); window.removeEventListener('focus', detectChanges); window.removeEventListener('message', receive); button.remove() } }
}

/** Attach durable draft saving after the part has loaded (not during import). */
export function attachPartDraft({ context, storage = partDraftStorage, broadcast = nadocBroadcast }) {
  const announce = () => window.opener?.postMessage({ type: 'nadoc-part-editor', key: context.key, assemblyDoc: context.assemblyDoc }, location.origin)
  const unsubscribe = broadcast.onMessage(data => { if (data.type === 'part-editors-request') announce() })
  announce()
  window.addEventListener('pagehide', () => unsubscribe?.(), { once: true })
  return async content => {
    const normalized = nativeContent(content)
    await storage.change(context.key, current => ({ ...context, ...current, content: normalized }))
    announce()
    broadcast.emit?.('part-draft-changed', { assemblyDoc: context.assemblyDoc })
    return true
  }
}
