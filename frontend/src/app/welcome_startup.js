import { isStartupShortcut } from '../shared/startup_input.js'
import { prepareLibraryPart } from '../shared/prepared_part.js'
import { prepareWelcomePresentation, finishWelcomePresentation } from './startup_presentation.js'
import { initLibraryPanel } from '../ui/library_panel.js'
import { docHeaders } from '../shared/doc_id.js'
import { showToast } from '../ui/toast.js'
import { initFileLoadDialog } from '../ui/file_load_dialog.js'

let earlyPanel = null
let handlers = null
let stopEarlyActions = () => {}

export function finishWelcomeStartup() {
  stopEarlyActions()
  finishWelcomePresentation()
}

// Only the workspace reads needed by welcome bypass the editor client. All
// mutations retain the normal client, document scope, and operation handling.
export function createWelcomeAPI({ loadEditor, getAPI, fetchJSON }) {
  const readPaths = {
    listLibraryFiles: () => '/library/files',
    libraryDiskUsage: () => '/library/disk-usage',
    listActiveJobs: () => '/jobs/active',
    getCollaborationPeerStatuses: () => '/collaboration/peers/status',
    listPeerLibraryFiles: id => `/collaboration/peers/${encodeURIComponent(id)}/library/files`,
  }
  return new Proxy({}, {
    get: (_, name) => async (...args) => {
      const api = getAPI()
      if (readPaths[name]) return api ? api[name](...args) : fetchJSON(readPaths[name](...args))
      await loadEditor()
      return getAPI()[name](...args)
    },
  })
}

export function startWelcome(loadEditor, initialFiles) {
  prepareWelcomePresentation()
  // File/Help menus are already in the HTML. Retain an early menu click until
  // its editor-owned listener exists, rather than silently dropping the action.
  const menu = document.getElementById('menu-bar')
  let menuActionPending = false
  let finishPending = false
  const menuClick = async event => {
    const target = event.target.closest('.dropdown-item')
    if (!target) return
    event.preventDefault()
    event.stopImmediatePropagation()
    if (menuActionPending) return
    menuActionPending = true
    try {
      await loadEditor()
      menu.removeEventListener('click', menuClick, true)
      document.removeEventListener('keydown', earlyKey, true)
      if (target.isConnected) target.click()
    } catch (error) {
      showToast(`Could not start editor: ${error.message}`, { severity: 'error' })
    } finally { menuActionPending = false; if (finishPending) stopEarlyActions() }
  }
  const earlyKey = async event => {
    if (!isStartupShortcut(event)) return
    event.preventDefault()
    event.stopImmediatePropagation()
    if (menuActionPending) return
    menuActionPending = true
    const { key, code, ctrlKey, metaKey, shiftKey, altKey } = event
    try {
      await loadEditor()
      menu?.removeEventListener('click', menuClick, true)
      document.removeEventListener('keydown', earlyKey, true)
      document.dispatchEvent(new KeyboardEvent('keydown', { key, code, ctrlKey, metaKey, shiftKey, altKey, bubbles: true }))
    } catch (error) {
      showToast(`Could not start editor: ${error.message}`, { severity: 'error' })
    } finally { menuActionPending = false; if (finishPending) stopEarlyActions() }
  }
  menu?.addEventListener('click', menuClick, true)
  document.addEventListener('keydown', earlyKey, true)
  stopEarlyActions = () => {
    if (menuActionPending) { finishPending = true; return }
    menu?.removeEventListener('click', menuClick, true)
    document.removeEventListener('keydown', earlyKey, true)
  }
  let finishListing
  const listed = new Promise(resolve => { finishListing = resolve })
  const api = createWelcomeAPI({
    loadEditor, getAPI: () => handlers?.api,
    fetchJSON: async path => {
      try {
        if (path === '/library/files' && initialFiles) return await initialFiles
        if (path !== '/library/files') await listed
        const response = await fetch(`/api${path}`, { headers: docHeaders(), signal: AbortSignal.timeout(30000) })
        if (!response.ok) throw new Error(`Workspace request failed (${response.status})`)
        return await response.json()
      } finally {
        if (path === '/library/files') finishListing()
      }
    },
  })
  const callbacks = Object.fromEntries([
    'onOpenPart', 'onOpenAssembly', 'onNewPart', 'onNewAssembly', 'onImportCadnano', 'onImportScadnano',
  ].map(name => [name, async (...args) => {
    if (menuActionPending) return
    menuActionPending = true
    let earlyLoad = null
    try {
      if (name === 'onOpenPart' && !handlers) {
        // Acknowledge the actual click before either editor startup or native
        // geometry can delay it. Hand the pending result to normal file-open
        // ownership as soon as the editor is ready, including cancellation.
        earlyLoad = initFileLoadDialog()
        earlyLoad.show('Opening Part')
        earlyLoad.appendLog(`Path: ${args[0]}`)
        earlyLoad.setProgress(0, 'Starting editor and opening file…')
        const prepared = prepareLibraryPart(...args)
        void prepared.catch(() => {}) // The file-open handler reports rejection.
        await loadEditor()
        return await handlers[name]?.(...args, prepared)
      }
      await loadEditor()
      return await handlers[name]?.(...args)
    } catch (error) {
      if (earlyLoad) earlyLoad.showError(`Could not open part: ${error.message}`)
      showToast(`Could not start editor: ${error.message}`, { severity: 'error' })
    } finally { menuActionPending = false; if (finishPending) stopEarlyActions() }
  }]))
  earlyPanel = initLibraryPanel({ api, ...callbacks })
  return listed
}

// Adopt the same DOM, selection, requests and timers. Boot must not rebuild the
// list or scan twice when the editor finishes loading.
export function attachWelcomePanel(options) {
  handlers = options
  return earlyPanel ?? initLibraryPanel(options)
}
