/**
 * Cross-tab coordination for the 3D editor.
 *
 * Owns BroadcastChannel routing, editor discovery, selection mirroring, and
 * same-file co-edit warnings. The composition root supplies live subsystem
 * handles and two getters for state that is established during boot.
 */
import { createSelectionController } from '../scene/selection_controller.js'
import { selectedStrandIds } from '../scene/selection_model.js'
import { countCoeditingSiblings } from '../ui/sync_badge.js'
import { docHeadersFor, getDocId } from '../shared/doc_id.js'
import { createDesignRefreshQueue } from './design_refresh_queue.js'
import { initEditorHost } from '../shared/editor_session.js'
import { initPartSync } from '../shared/part_sync.js'

export function initCrossTabSync({
  api,
  assemblyRefresh,
  broadcast,
  getPartEditContext,
  getWorkspacePath,
  lifecycleSync,
  selectionManager,
  showToast,
  store,
  syncBadge,
}) {
  const editorHost = initEditorHost({ broadcast, getDocId, store })
  const editorRegistry = new Map()
  const otherTabDocs = new Map()
  let syncingSelection = false
  let lastAnnouncedDesignId = null
  let docClobberWarned = false
  const refreshQueue = createDesignRefreshQueue({
    getDesign: options => api.getDesign(options),
    getGeometry: ids => api.getGeometry(ids),
    setReloading: value => lifecycleSync.setReloadingFromSSE(value),
  })
  const partSync = initPartSync({ getDocId,
    getDesignId: () => store.getState().assemblyActive ? null : store.getState().currentDesign?.id,
    getRevision: () => api.currentRevisionWatermark(),
    resetRevision: () => api.resetRevisionWatermark(),
    refresh: () => refreshQueue.request({}),
  })

  function renderEditorDropdown() {
    const dropdown = document.getElementById('editor-tab-dropdown')
    if (!dropdown) return
    dropdown.replaceChildren()
    if (editorRegistry.size === 0) {
      dropdown.style.display = 'none'
      return
    }
    for (const { windowName, designName } of editorRegistry.values()) {
      const button = document.createElement('button')
      button.className = 'dropdown-item'
      button.textContent = designName || 'Untitled'
      button.addEventListener('click', () => window.open('', windowName)?.focus())
      dropdown.appendChild(button)
    }
    const separator = document.createElement('hr')
    separator.style.cssText = 'border:none;border-top:1px solid #30363d;margin:4px 0'
    dropdown.appendChild(separator)
    const newButton = document.createElement('button')
    newButton.className = 'dropdown-item'
    newButton.textContent = 'Open New Editor ↗'
    newButton.addEventListener('click', () => editorHost.open(true))
    dropdown.appendChild(newButton)
    dropdown.style.display = ''
  }

  function announceDocumentPresence() {
    const state = store.getState()
    const designId = state.currentDesign?.id ?? null
    if (!designId) return
    broadcast.emit('doc-presence', {
      designId,
      docName: state.currentDesign?.metadata?.name ?? null,
      docAssembly: !!state.assemblyActive,
      workspacePath: getWorkspacePath(),
    })
  }

  function refreshCoediting() {
    syncBadge.setSiblingCoediting(
      countCoeditingSiblings(getWorkspacePath(), getDocId(), [...otherTabDocs.values()]),
    )
  }

  function maybeWarnDocClobber(otherId, otherName, otherAssembly) {
    if (docClobberWarned) return
    const state = store.getState()
    const ownId = state.currentDesign?.id ?? null
    if (state.assemblyActive || otherAssembly || !ownId || !otherId || ownId === otherId) return
    docClobberWarned = true
    showToast(
      `Another tab is editing "${otherName ?? 'a different design'}". This backend holds `
      + 'one document at a time — edits from the two tabs may overwrite each other.',
      { severity: 'warning' },
    )
  }

  const unsubscribeStore = store.subscribe((newState, previousState = {}) => {
    if (newState.selection !== previousState.selection && !syncingSelection) {
      const strandIds = selectedStrandIds(newState)
      // Design reconciliation rebuilds the canonical selection object even when
      // its strand owners are unchanged. Echoing that rebuild reselects entire
      // connected strands in the cadnano editor after a pencil ligation.
      const previousIds = new Set(selectedStrandIds(previousState))
      const changed = strandIds.length !== previousIds.size
        || strandIds.some(id => !previousIds.has(id))
      const items = newState.selection?.items ?? []
      if (!newState.assemblyActive && items.length && items.every(r => r.kind === 'base')) {
        const previous = previousState.selection?.items ?? []
        if (items.length !== previous.length || items.some((r, i) => r.key !== previous[i].key)) {
          broadcast.emit('selection-changed', { baseKeys: items.map(r => r.key) })
        }
      } else if (strandIds.length > 0 && changed) broadcast.emit('selection-changed', { strandIds })
    }
    const designId = newState.currentDesign?.id ?? null
    if (designId !== lastAnnouncedDesignId) {
      lastAnnouncedDesignId = designId
      docClobberWarned = false
      announceDocumentPresence()
    }
  })

  const unsubscribeBroadcast = broadcast.onMessage(async data => {
    const {
      type, strandIds, source, windowName, designName,
      instanceId, designId, docName, docAssembly,
    } = data
    if (type === 'file-saved' && data.path) {
      lifecycleSync.registerSiblingSave(data.path, broadcast.isSameDoc(data))
      return
    }
    if (type === 'doc-presence-request') announceDocumentPresence()
    if (type === 'doc-goodbye') {
      otherTabDocs.delete(source)
      refreshCoediting()
    }
    if (type === 'doc-presence') {
      otherTabDocs.set(source, {
        designId,
        docName,
        docAssembly,
        workspacePath: data.workspacePath ?? null,
        docId: data.docId ?? null,
      })
      refreshCoediting()
      if (broadcast.isSameDoc(data)) maybeWarnDocClobber(designId, docName, docAssembly)
    }
    if (type === 'design-changed') {
      if (!broadcast.isSameDoc(data)
          && (!data.designId || data.designId !== store.getState().currentDesign?.id)) return
      lifecycleSync.markSameDocActivity()
      if (store.getState().assemblyActive) return
      const geometryUnchanged = data.geometry_unchanged === true
      const changedHelixIds = Array.isArray(data.changed_helix_ids)
        ? data.changed_helix_ids.filter(Boolean)
        : []
      const startedAt = performance.now()
      const mode = geometryUnchanged
        ? 'design-only'
        : changedHelixIds.length ? `design+partial-geometry(${changedHelixIds.length})` : 'design+geometry'
      syncBadge.syncLog('info', 'BC-SYNC-START', `${mode} source=${source?.slice(0, 8) ?? '?'}`)
      console.info(`[cross-tab-sync] start ${mode}`, { source })
      try {
        await refreshQueue.request(data)
      } finally {
        const elapsedMs = Math.round(performance.now() - startedAt)
        syncBadge.syncLog('info', 'BC-SYNC-END', `${mode} ${elapsedMs}ms`)
        console.info(`[cross-tab-sync] end ${mode} ${elapsedMs}ms`, { source })
      }
    }
    if (type === 'editor-selection-request' && broadcast.isSameDoc(data)) {
      const state = store.getState()
      const items = state.selection?.items ?? []
      if (!state.assemblyActive && items.length && items.every(r => r.kind === 'base')) {
        broadcast.emit('editor-selection', { target: source, baseKeys: items.map(r => r.key) })
      } else {
        const ids = selectedStrandIds(state)
        if (ids.length) broadcast.emit('editor-selection', { target: source, strandIds: ids })
      }
    }
    if (type === 'selection-changed') {
      if (!broadcast.isSameDoc(data)) return
      syncingSelection = true
      try {
        if (data.baseKeys?.length) {
          if (!store.getState().assemblyActive) createSelectionController({ store }).replace(
            data.baseKeys.map(key => ({ kind: 'base', key })))
        } else selectionManager.setMultiHighlight(strandIds ?? [])
      } finally {
        syncingSelection = false
      }
    }
    if (type === 'editor-announce' || type === 'editor-title-changed') {
      editorRegistry.set(source, { windowName, designName })
      renderEditorDropdown()
    }
    if (type === 'editor-goodbye') {
      editorRegistry.delete(source)
      renderEditorDropdown()
    }
    if (type === 'part-draft-applied' && broadcast.isSameDoc(data)
        && data.assemblyId === store.getState().currentAssembly?.id) {
      assemblyRefresh.requestRefresh(instanceId, 'saved part draft')
    }
    if (type === 'part-design-updated') {
      syncBadge.syncLog('info', 'BC-RX', `part-design-updated id=${instanceId}`)
      assemblyRefresh.requestRefresh(instanceId, 'broadcast')
      const context = getPartEditContext()
      if (context?.instanceId === instanceId && !context.saveDraft) {
        try {
          const response = await fetch(`/api/assembly/instances/${instanceId}/design`, {
            headers: docHeadersFor(context.assemblyDoc),
          })
          if (response.ok) {
            const body = await response.json()
            if (body?.design) await api.importDesign(JSON.stringify(body.design))
          }
        } catch (error) {
          console.warn('[sync] part-edit re-import failed:', error?.message ?? error)
        }
      }
    }
    if (type === 'session-closed' || (type === 'context-edit-ended' && broadcast.isSameDoc(data))) {
      try { window.close() } catch { /* best-effort */ }
      setTimeout(() => { window.location.href = '/' }, 50)
    }
  })

  broadcast.emit('editor-list-request')
  broadcast.emit('doc-presence-request')
  announceDocumentPresence()

  return {
    editorHost,
    announceDocumentPresence,
    refreshCoediting,
    dispose() {
      editorHost.dispose()
      partSync.dispose()
      refreshQueue.dispose()
      unsubscribeStore?.()
      unsubscribeBroadcast?.()
    },
  }
}
