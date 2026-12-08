// File open / save operations (design + assembly).
//
// Extracted verbatim from main.js's "File open / save" + "Assembly file save
// helpers" regions (Tier-5 carve-up, extraction #52). These are the cohesive
// file-IO operations — reading the active design's .nadoc from the server,
// writing it back through a File System Access API handle, "Save As" via the
// file-browser dialog, and the part-edit save-back-to-assembly path.
//
// Deliberately LEFT in main.js (the lifecycle spine — called from 20+ sites and
// not file-IO per se): _resetForNewDesign / _enterAssemblyMode /
// _exitAssemblyMode, plus the mutable file/path state (_fileHandle /
// _assemblyFileHandle / _assemblyName / _workspacePath / _assemblyWorkspacePath /
// _partEditContext) and its setters, and _updateAssemblyTitle. Those flow in as
// get/set shims + injected fns so the lifted operations stay verbatim.
//
// The dead _pickOpenFile (showOpenFilePicker wrapper, zero callers in the design
// editor — the cadnano editor has its own copy) was dropped, not carried.

import { openFileBrowser } from './file_browser.js'
import { showToast } from './toast.js'
import { nadocBroadcast } from '../shared/broadcast.js'
import { docHeaders } from '../shared/doc_id.js'
import { createDocumentRequestScope } from '../api/document_request_scope.js'
import { initRecipeFileRecovery } from './part_recipe_file_recovery.js'
import { createFileOpenTasks } from './file_open_task.js'

/**
 * @param {object} deps
 * @param {object}   deps.store
 * @param {object}   deps.api
 * @param {Function} deps.setSyncStatus  (state, label)
 * @param {Function} deps.syncLog        (level, tag, msg)
 * @param {object}   deps.libraryPanel   (optional .refresh())
 * @param {Function} deps.updateAssemblyTitle
 * @param {Function} deps.setWorkspacePath
 * @param {Function} deps.setFileName
 * @param {Function} deps.setAssemblyWorkspacePath
 * @param {Function} deps.setFileHandle
 * @param {Function} deps.setAssemblyFileHandle
 * @param {Function} deps.setAssemblyName
 * @param {Function} deps.getWorkspacePath
 * @param {Function} deps.getAssemblyWorkspacePath
 * @param {Function} deps.getAssemblyName
 * @param {Function} deps.getPartEditContext
 * @param {Function} deps.flushPresentation Returns the current persistence-chain promise (stable until another write is queued).
 * @returns {{getDesignContent, exportDesign, saveToWorkspace, savePartToAssembly, saveToHandle, saveAs, saveAssemblyToHandle, saveAssemblyAs}}
 */
export function initFileIo({
  store, api,
  setSyncStatus, syncLog,
  libraryPanel,
  updateAssemblyTitle,
  setWorkspacePath, setFileName, setAssemblyWorkspacePath,
  setFileHandle, setAssemblyFileHandle, setAssemblyName,
  getWorkspacePath, getAssemblyWorkspacePath, getAssemblyName, getPartEditContext,
  flushPresentation = () => undefined,
}) {
  const recipeRecovery = initRecipeFileRecovery()

  // The wrapper/revision may change as visibility persistence settles. Bind to
  // the document incarnation and design ID, not the pre-drain model reference.
  // This scope exists only for the save; all listeners retire in finally.
  async function partTask(run, failure = null) {
    const scope = createDocumentRequestScope(), generation = scope.capture()
    const headers = docHeaders()
    let designId = store.getState().currentDesign?.id
    const alive = () => scope.isCurrent(generation) &&
      docHeaders()['X-NADOC-Doc'] === headers['X-NADOC-Doc'] &&
      !store.getState().assemblyActive && !!store.getState().currentDesign
    const current = () => alive() && store.getState().currentDesign.id === designId
    const requireCurrent = () => {
      if (!current()) throw new Error('The document changed while saving. Save the current document again.')
    }
    const context = {
      headers, requireCurrent,
      async settle() {
        requireCurrent()
        let pending = flushPresentation()
        for (;;) {
          await pending
          requireCurrent()
          const latest = flushPresentation()
          if (latest === pending) return
          pending = latest
        }
      },
      acceptSave(result) {
        // Save As may legitimately mint a new ID. Accept only that response's
        // identity, still in this exact document incarnation.
        const savedId = result?.design?.id ?? result?.design_id ?? designId
        if (!alive() || store.getState().currentDesign.id !== savedId) requireCurrent()
        designId = savedId
        requireCurrent()
      },
    }
    try {
      requireCurrent()
      return await run(context)
    } catch (error) {
      showToast(`Save failed: ${error.message}`, { severity: 'error' })
      return failure
    } finally { scope.dispose() }
  }

  async function readDesign(context) {
    context.requireCurrent()
    const response = await fetch('/api/design/export', { headers: context.headers })
    context.requireCurrent()
    return response.ok ? response : null
  }

  async function readContent(context) {
    const response = await readDesign(context)
    if (!response) return null
    const content = await response.text()
    context.requireCurrent()
    return content
  }

  /** Fetch the active design's .nadoc JSON from the server. */
  async function getDesignContent() {
    return partTask(async context => {
      await context.settle()
      return readContent(context)
    })
  }

  /** Download the checked server artifact after presentation writes settle. */
  async function exportDesign() {
    return partTask(async context => {
      await context.settle()
      const response = await readDesign(context)
      if (!response) return false
      const blob = await response.blob()
      context.requireCurrent()
      const filename = (response.headers.get('Content-Disposition') ?? '').match(/filename="([^"]+)"/)?.[1] ?? 'design.nadoc'
      const url = URL.createObjectURL(blob), link = document.createElement('a')
      try {
        link.href = url
        link.download = filename
        document.body.appendChild(link)
        link.click()
      } finally {
        link.remove()
        URL.revokeObjectURL(url)
      }
      return true
    }, false)
  }

  let draftSaveChain = Promise.resolve()

  /** Retain standalone drafts; context mode keeps its explicit Save & return. */
  async function savePartToAssembly({ silent = false } = {}) {
    const ctx = getPartEditContext()
    if (!ctx) return null
    if (ctx.contextSession) return silent ? null : ctx.save()
    if (ctx.saveDraft) {
      const pending = draftSaveChain.then(async () => {
        if (ctx !== getPartEditContext()) return null
        const content = await getDesignContent()
        if (!content || ctx !== getPartEditContext()) return null
        try {
          const saved = await ctx.saveDraft(content)
          setSyncStatus('green', 'draft saved — update in assembly or close this tab')
          return saved
        } catch (error) {
          setSyncStatus('red', 'draft save error')
          if (!silent) showToast(error.message, { severity: 'error' })
          return null
        }
      })
      draftSaveChain = pending.catch(() => null)
      return pending
    }
    const content = await getDesignContent()
    if (!content) {
      if (!silent) showToast('Failed to read design.', { severity: 'error' })
      return null
    }
    // Save-back targets the ASSEMBLY's doc (this tab edits on its own isolated doc).
    const result = await api.patchInstanceDesign(ctx.instanceId, content, { docId: ctx.assemblyDoc })
    if (result) {
      syncLog('info', 'BC-TX', `part-design-updated id=${ctx.instanceId}`)
      setSyncStatus('green', silent ? 'auto-saved to assembly' : 'saved to assembly')
      nadocBroadcast.emit('part-design-updated', { instanceId: ctx.instanceId })
      if (!silent) {
        const modeEl = document.getElementById('mode-indicator')
        modeEl.textContent = `PART EDIT — ${ctx.name} ✓ saved`
        setTimeout(() => { modeEl.textContent = `PART EDIT — ${getPartEditContext()?.name}` }, 2000)
      }
    } else {
      setSyncStatus('red', 'save error')
      syncLog('err', 'BC-TX', `patchInstanceDesign failed for id=${ctx.instanceId}`)
      if (!silent) showToast('Save to assembly failed — assembly session may have expired.', { severity: 'error' })
    }
    return result
  }

  /** Save design to an existing file handle (in-place overwrite). */
  async function writeHandle(handle, context) {
    const content = await readContent(context)
    if (!content) { showToast('Failed to read design from server.', { severity: 'error' }); return false }
    let writable
    try {
      writable = await handle.createWritable()
      context.requireCurrent()
      await writable.write(content)
      context.requireCurrent()
      await writable.close()
      writable = null
      context.requireCurrent()
    } catch (e) {
      try { await writable?.abort?.() } catch { /* preserve the original failure */ }
      throw e
    }
    return true
  }

  async function saveToHandle(handle) {
    return partTask(async context => {
      await context.settle()
      return writeHandle(handle, context)
    }, false)
  }

  /** Workspace Save and its optional file-handle mirror share one origin. */
  async function saveToWorkspace(path, { fileHandle = null } = {}) {
    return partTask(async context => {
      await context.settle()
      const result = await api.saveDesignToWorkspace(path)
      if (!result) return false
      context.acceptSave(result)
      if (fileHandle) {
        await context.settle()
        return writeHandle(fileHandle, context)
      }
      return true
    }, false)
  }

  /** Save As — server-side only.  Updates session identity to the chosen path. */
  async function saveAs() {
    if (getPartEditContext()?.contextSession) {
      showToast('Return from assembly context before saving an independent part.', { severity: 'warning' })
      return false
    }
    const { currentDesign } = store.getState()
    if (!currentDesign) { showToast('No design to save.', { severity: 'error' }); return }
    const workspacePath = getWorkspacePath()
    const stem = workspacePath
      ? workspacePath.replace(/\.nadoc$/i, '').split('/').pop()
      : (currentDesign.metadata?.name ?? 'design')
    return partTask(async context => {
      const result = await openFileBrowser({
        title: 'Save Part As',
        mode: 'save',
        fileType: 'part',
        suggestedName: stem,
        suggestedExt: '.nadoc',
        api,
      })
      if (!result) return null
      await context.settle()
      setSyncStatus('yellow', 'saving…')
      const r = await api.saveDesignAs(result.path, result.overwrite ?? false)
      if (r) {
        context.acceptSave(r)
        setFileHandle(null)
        setWorkspacePath(result.path)
        setFileName(result.name)
        setSyncStatus('green', 'saved')
        libraryPanel?.refresh()
      } else {
        context.requireCurrent()
        setSyncStatus('red', 'save error')
      }
      return r
    })
  }

  async function saveAssemblyToHandle(handle) {
    const content = await api.getAssemblyContent()
    if (!content) { showToast('Failed to read assembly from server.', { severity: 'error' }); return false }
    try {
      const writable = await handle.createWritable()
      await writable.write(content)
      await writable.close()
    } catch (e) {
      showToast(`Save failed: ${e.message}`, { severity: 'error' })
      return false
    }
    return true
  }

  async function saveAssemblyAs() {
    const { currentAssembly } = store.getState()
    const assemblyWorkspacePath = getAssemblyWorkspacePath()
    const stem = assemblyWorkspacePath
      ? assemblyWorkspacePath.replace(/\.nass$/i, '').split('/').pop()
      : (getAssemblyName() ?? currentAssembly?.metadata?.name ?? 'assembly')
    const result = await openFileBrowser({
      title: 'Save Assembly As',
      mode: 'save',
      fileType: 'assembly',
      suggestedName: stem,
      suggestedExt: '.nass',
      api,
    })
    if (!result) return
    const r = await api.saveAssemblyAs(result.path, result.overwrite ?? false)
    if (r) {
      setAssemblyFileHandle(null)
      setAssemblyName(result.name)
      setAssemblyWorkspacePath(result.path)
      updateAssemblyTitle()
      libraryPanel?.refresh()
    }
  }

  return { getDesignContent, exportDesign, saveToWorkspace, savePartToAssembly, saveToHandle, saveAs, saveAssemblyToHandle, saveAssemblyAs, recipeRecovery }
}

/**
 * Open-orchestration: load a part (.nadoc) or assembly (.nass) from the server
 * into the editor, driving the file-load overlay dialog through the fetch →
 * import → build pipeline.
 *
 * Extracted verbatim from main.js's "Library panel" region (the two
 * `_openPartFromServer` / `_openAssemblyFromServer` functions — Tier-5 carve-up,
 * extraction #59). Kept a SEPARATE factory from initFileIo (above) because the
 * open path's dependency surface is disjoint: it needs the file-load overlay
 * helpers, the lifecycle spine, and the one-shot assembly-load stash setters,
 * none of which the save-content ops touch. A second focused factory keeps each
 * test surface small and dodges reordering the locked initFileIo init.
 *
 * The lifecycle spine (resetForNewDesign / enterAssemblyMode), the file-load
 * overlay helpers (showFileLoad / flAppendLog / flSetProgress / flShowError /
 * flShowSuccess), and the mutable file/assembly state stay in main.js and flow
 * in as injected fns + setters so the lifted bodies stay verbatim.
 *
 * @param {object} deps
 * @param {object}   deps.store
 * @param {object}   deps.api
 * @param {Function} deps.showFileLoad     (header)
 * @param {Function} deps.flAppendLog      (msg, type?)
 * @param {Function} deps.flSetProgress    (pct, msg)
 * @param {Function} deps.flShowError      (msg)
 * @param {Function} deps.flShowSuccess    (msg) → Promise
 * @param {Function} deps.resetForNewDesign
 * @param {Function} deps.setFileName
 * @param {Function} deps.setWorkspacePath
 * @param {Function} deps.hideWelcome
 * @param {Function} deps.showWelcome
 * @param {Function} deps.revealWorkspaceForEmptyPart
 * @param {Function} deps.fitToView
 * @param {Function} deps.enterAssemblyMode
 * @param {Function} deps.setAssemblyWorkspacePath
 * @param {Function} deps.setAssemblyName
 * @param {Function} deps.setAssemblyFileHandle
 * @param {Function} deps.setAssemblyLoadOnProgress  (cb|null) — stash read by the assembly rebuild subscriber
 * @param {Function} deps.setAssemblyLoadSettle      ({resolve,reject}|null)
 * @returns {{openPartFromServer, openAssemblyFromServer}}
 */
export function initFileOpen({
  store, api,
  showFileLoad, flAppendLog, flSetProgress, flShowError, flShowSuccess,
  resetForNewDesign, setFileName, setWorkspacePath, hideWelcome, showWelcome,
  revealWorkspaceForEmptyPart, fitToView, enterAssemblyMode,
  setAssemblyWorkspacePath, setAssemblyName, setAssemblyFileHandle,
  setAssemblyLoadOnProgress, setAssemblyLoadSettle,
  setFileLoadCancel, hideFileLoad = () => {}, exitAssemblyMode = () => {},
}) {
  const tasks = createFileOpenTasks({ setCancel: setFileLoadCancel,
    progress: flSetProgress, log: flAppendLog, discard: () => api.discardOpenedDocument(),
    reset: () => {
      setAssemblyLoadOnProgress(null); setAssemblyLoadSettle(null)
      exitAssemblyMode(); resetForNewDesign()
      store.setState({ currentAssembly: null, activeInstanceId: null })
      setWorkspacePath(null); setAssemblyWorkspacePath(null); setFileName(null)
    }, hide: hideFileLoad, welcome: showWelcome })
  function _partNameFromPath(path, name) {
    const raw = name || String(path || '').split(/[\\/]/).pop() || 'Part'
    return raw.replace(/\.[^.]+$/, '') || raw
  }

  async function openPartFromServer(path, name, prepared) {
    const task = tasks.begin()
    if (!task) return false
    showFileLoad('Opening Part', { resume: prepared !== undefined })
    flAppendLog(`Path: ${path}`)
    try {
      flSetProgress(10, 'Opening file on the server…')
      flAppendLog('Server is reading, migrating and validating the design…')
      resetForNewDesign()
      const partName = _partNameFromPath(path, name)
      const opened = await api.openLibraryPart(path, partName, { prepared, isCancelled: () => task.cancelled })
      if (await tasks.cancelled(task)) return false
      if (opened) {
        const identityMessages = {
          claimed: 'Legacy file identity registered at this workspace path.',
          confirmed: 'File identity and workspace path confirmed.',
          move: 'Moved file recognized; its design identity was retained.',
          copy: 'Copied file recognized; a new independent design identity was assigned.',
        }
        if (identityMessages[opened.identityDisposition]) {
          flAppendLog(identityMessages[opened.identityDisposition], 'info')
        }
        flAppendLog('Design imported successfully.', 'success')
        setFileName(partName)
        setWorkspacePath(path)
        hideWelcome()
        revealWorkspaceForEmptyPart()
        fitToView({ opening: true })
        await flShowSuccess('Part loaded successfully')
        return true
      } else {
        const err = store.getState().lastError
        flAppendLog(`Import failed: ${err?.message ?? 'unknown error'}`, 'error')
        flShowError('Failed to import part.')
        showWelcome()
      }
    } catch (e) {
      if (await tasks.cancelled(task)) return false
      flAppendLog(`Exception: ${e?.message ?? String(e)}`, 'error')
      flShowError('Could not load part.')
    } finally { tasks.finish(task) }
    return false
  }

  async function openAssemblyFromServer(path) {
    const task = tasks.begin()
    if (!task) return false
    showFileLoad('Opening Assembly')
    flAppendLog(`Path: ${path}`)
    let _hasInstanceErrors = false
    try {
      flSetProgress(10, 'Opening assembly on the server…')
      flAppendLog('Server is reading, parsing and validating the assembly…')

      // The geometry build is owned by the assembly subscriber (mode-enter for a
      // fresh open, the assemblyChanged branch for a reload while already in
      // assembly mode).  Stash a one-shot progress callback + completion promise
      // BEFORE importing so whichever branch fires drives THIS dialog and the
      // build happens exactly once — at cylinders, never the saved representation.
      // (Previously we ALSO built explicitly here, then the subscriber rebuilt
      // again: a full throwaway build at the saved rep — ~24 s for surface.)
      let _resolveBuilt, _rejectBuilt
      const built = new Promise((res, rej) => { _resolveBuilt = res; _rejectBuilt = rej })
      setAssemblyLoadOnProgress(({ stage, done, total, name, error }) => {
        if (stage === 'fetched') {
          flAppendLog('Geometry received from server')
          flSetProgress(55, 'Building parts…')
        } else if (stage === 'fetch_error') {
          flAppendLog('Geometry fetch failed — trying per-part fallback…', 'warn')
        } else if (stage === 'instance_built') {
          const pct = 55 + Math.round((done / total) * 45)
          flSetProgress(pct, `Part ${done} / ${total}`)
          flAppendLog(`  ✓ ${name ?? `Part ${done}`}`, 'success')
        } else if (stage === 'instance_error') {
          const pct = 55 + Math.round((done / total) * 45)
          flSetProgress(pct, `Part ${done} / ${total}`)
          flAppendLog(`  ✗ ${name ?? `Part ${done}`}: ${error}`, 'error')
          _hasInstanceErrors = true
        }
      })
      setAssemblyLoadSettle({ resolve: _resolveBuilt, reject: _rejectBuilt })

      const ok = await api.openLibraryAssembly(path, { isCancelled: () => task.cancelled })
      if (await tasks.cancelled(task)) return false
      if (!ok) {
        setAssemblyLoadOnProgress(null)
        setAssemblyLoadSettle(null)
        const err = store.getState().lastError
        flAppendLog(`Import failed: ${err?.message ?? 'unknown error'}`, 'error')
        flShowError('Failed to import assembly.')
        return
      }

      const assembly = store.getState().currentAssembly
      const instances = assembly?.instances ?? []
      const visible   = instances.filter(i => i.visible !== false)
      flAppendLog(`Assembly parsed — ${visible.length} part${visible.length !== 1 ? 's' : ''}`, 'success')
      flSetProgress(40, `Loading ${visible.length} part${visible.length !== 1 ? 's' : ''}…`)

      setAssemblyName(path.replace(/\.nass$/i, ''))
      setAssemblyFileHandle(null)
      setAssemblyWorkspacePath(path)

      if (visible.length > 0) {
        flAppendLog('Fetching part geometry…')
      } else {
        // Nothing to build — release the stash so the subscriber's empty rebuild
        // doesn't leave us awaiting a promise nothing settles.
        setAssemblyLoadOnProgress(null)
        setAssemblyLoadSettle(null)
        _resolveBuilt()
      }

      // Enter assembly mode.  Fresh open: this flips assemblyActive → the
      // mode-enter branch builds (consuming the stash + framing the camera).
      // Reload while already in assembly mode: the build already fired from the
      // import above; this is a no-op for the build.
      enterAssemblyMode()

      try {
        await built
      } catch (e) {
        _hasInstanceErrors = true
        flAppendLog(`Build failed: ${e?.message ?? String(e)}`, 'error')
      }

      if (await tasks.cancelled(task)) return false

      if (_hasInstanceErrors) {
        flAppendLog('Assembly loaded with errors.', 'warn')
        flShowError('Some parts failed to load.')
      } else {
        flAppendLog('All parts loaded successfully.', 'success')
        await flShowSuccess('Assembly loaded successfully')
      }
      return !_hasInstanceErrors
    } catch (e) {
      setAssemblyLoadOnProgress(null)
      setAssemblyLoadSettle(null)
      flAppendLog(`Exception: ${e?.message ?? String(e)}`, 'error')
      flShowError('Could not load assembly.')
    } finally { tasks.finish(task) }
    return false
  }

  return { openPartFromServer, openAssemblyFromServer }
}

// ── initFileSave (mode-aware Save / Save As dispatch, extraction #60) ─────────
//
// Thin dispatch layer OVER initFileIo: routes the unified "Save File" / "Save As"
// items (and Ctrl+S / Ctrl+Shift+S) to the assembly or design save path by
// `store.getState().assemblyActive`, reading the mutable file/path state
// (workspace paths + File System Access handles) and the export-rep guard through
// injected getters. A single Save / Save As entry serves both modes.
//
// Kept a SEPARATE factory from initFileIo (the underlying file-IO ops) because
// this is the routing/policy layer that consumes `fileIo` as a dependency — and
// because its deps land much later in main() (`_exportRepActive` ~8772), it is
// initialized at a different point than initFileIo (~7216). `_lifecycleSync`'s
// `selfSavedPaths` Set flows in by reference so the 5-second self-save suppression
// shares the exact instance the autosave subscribers read.
/**
 * @param {object}   deps.store
 * @param {object}   deps.api
 * @param {object}   deps.fileIo                   initFileIo result (saveToHandle/saveAs/saveAssemblyToHandle/saveAssemblyAs)
 * @param {object}   deps.syncBadge                initSyncBadge result (setSyncStatus/syncLog)
 * @param {Function} deps.getWorkspacePath         () => _workspacePath
 * @param {Function} deps.getFileHandle            () => _fileHandle
 * @param {Function} deps.getAssemblyWorkspacePath () => _assemblyWorkspacePath
 * @param {Function} deps.getAssemblyFileHandle    () => _assemblyFileHandle
 * @param {Function} deps.getExportRepActive       () => _exportRepActive
 * @param {Function} deps.setAssemblyWorkspacePath (path) => void
 * @param {Set}      deps.selfSavedPaths           _lifecycleSync.selfSavedPaths (by reference)
 */
export function initFileSave({
  store, api, fileIo, syncBadge,
  getWorkspacePath, getFileHandle,
  getAssemblyWorkspacePath, getAssemblyFileHandle,
  getExportRepActive, setAssemblyWorkspacePath,
  selfSavedPaths, getPartEditContext = () => null,
}) {
  // "Save File" dispatch by mode: route to the assembly save path when
  // assemblyActive, else the design save path.
  async function saveDispatch() {
    if (getPartEditContext()?.contextSession) return fileIo.savePartToAssembly()
    if (store.getState().assemblyActive) {
      await saveAssembly()
      return
    }
    const { currentDesign } = store.getState()
    if (!currentDesign) { showToast('No design to save.', { severity: 'error' }); return }
    const path = getWorkspacePath()
    const fileHandle = getFileHandle()
    if (path) {
      const scope = createDocumentRequestScope(), generation = scope.capture()
      syncBadge.syncLog('info', 'SAVE', `explicit save → ${path}`)
      syncBadge.setSyncStatus('yellow', 'saving…')
      selfSavedPaths.add(path)
      let saved = false
      try {
        saved = await fileIo.saveToWorkspace(path, { fileHandle })
        if (scope.isCurrent(generation)) syncBadge.setSyncStatus(saved ? 'green' : 'red', saved ? 'saved' : 'save error')
      } finally {
        scope.dispose()
        if (saved) setTimeout(() => selfSavedPaths.delete(path), 5000)
        else selfSavedPaths.delete(path)
      }
    } else if (fileHandle) {
      await fileIo.saveToHandle(fileHandle)
    } else {
      await fileIo.saveAs()
    }
  }

  async function saveAsDispatch() {
    if (store.getState().assemblyActive) {
      await saveAssemblyAsGuarded()
      return
    }
    await fileIo.saveAs()
  }

  async function saveAssembly() {
    const { currentAssembly } = store.getState()
    if (!currentAssembly) { showToast('No assembly to save.', { severity: 'error' }); return }
    if (getExportRepActive()) { showToast('Export in progress — try saving again in a moment.', { severity: 'warning' }); return }
    const wsPath = getAssemblyWorkspacePath()
    const fh = getAssemblyFileHandle()
    if (wsPath) {
      const r = await api.saveAssemblyAs(wsPath)
      if (r?.path) setAssemblyWorkspacePath(r.path)
      if (fh) await fileIo.saveAssemblyToHandle(fh)
    } else if (fh) {
      await fileIo.saveAssemblyToHandle(fh)
    } else {
      await fileIo.saveAssemblyAs()
    }
  }

  async function saveAssemblyAsGuarded() {
    const { currentAssembly } = store.getState()
    if (!currentAssembly) { showToast('No assembly to save.', { severity: 'error' }); return }
    if (getExportRepActive()) { showToast('Export in progress — try saving again in a moment.', { severity: 'warning' }); return }
    await fileIo.saveAssemblyAs()
  }

  return { saveDispatch, saveAsDispatch, saveAssembly, saveAssemblyAsGuarded }
}
