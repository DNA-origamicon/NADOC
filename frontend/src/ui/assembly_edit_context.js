import { mergeContextReturn } from './context_return.js'
import { captureContextPartView, freshContextPartView } from './context_part_view.js'
import * as THREE from 'three'
import { nadocBroadcast } from '../shared/broadcast.js'
import { getDocId, docHeadersFor } from '../shared/doc_id.js'
import { initAssemblyRenderer } from '../scene/assembly_renderer.js'

export function contextFrame(values) {
  const frame = new THREE.Matrix4().fromArray(values).transpose()
  if (Math.abs(frame.determinant()) < 1e-10) throw new Error('The selected instance has a singular placement.')
  return frame
}

export function transformContextView(view, matrix) {
  return { ...view,
    position: new THREE.Vector3(...view.position).applyMatrix4(matrix).toArray(),
    target: new THREE.Vector3(...view.target).applyMatrix4(matrix).toArray(),
    up: new THREE.Vector3(...view.up).transformDirection(matrix).toArray(),
  }
}

/** The normal part host owns tools/history. This module owns only its context. */
export function initAssemblyEditContext({ api, store, scene, camera, controls, showToast, assemblyRenderer, exitAssembly, setRepresentation,
  resetPart, revealPart, setName, setPartEditContext, enterAssembly, setAssemblyPath,
  getAssemblyPath, getWorkspacePath, setWorkspacePath, rightSidebar, stopPlayback, flushPresentation = async () => {},
  navigate = url => window.location.assign(url),
  replaceLocation = url => window.location.replace(url),
}) {
  let session = null, ghost = null, frame = null, banner = null, busy = false, resident = null, ended = false
  const params = new URLSearchParams(location.search)
  const captureView = () => ({ position: camera.position.toArray(), target: controls.target.toArray(),
    up: camera.up.toArray(), zoom: camera.zoom })
  function applyView(view) {
    if (!view?.position) return
    camera.position.fromArray(view.position); camera.up.fromArray(view.up)
    controls.target.fromArray(view.target); camera.zoom = view.zoom ?? 1
    camera.updateProjectionMatrix(); controls.update()
  }
  async function request(path, body, doc = getDocId()) {
    const response = await fetch(`/api${path}`, { method: body === undefined ? 'GET' : 'POST',
      headers: { ...docHeadersFor(doc), 'Content-Type': 'application/json' },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }) })
    const result = await response.json()
    if (!response.ok) {
      const error = new Error(typeof result.detail === 'string' ? result.detail : JSON.stringify(result.detail))
      error.status = response.status
      throw error
    }
    return result
  }
  async function enter(instance) {
    if (busy) return
    busy = true
    let pendingDoc = null
    const originalView = captureView()
    try {
      if (store.getState().busy || store.getState().deformToolActive) throw new Error('Finish the active operation before editing in context.')
      await stopPlayback?.()
      await flushPresentation()
      const assembly = store.getState().currentAssembly
      const cached = assemblyRenderer?.getInstanceBackboneEntries(instance.id)
      const result = await request('/assembly/edit-context', { instance_id: instance.id,
        view: { ...captureView(), assemblyPath: getAssemblyPath() } })
      pendingDoc = result.doc_id
      // Prepare the part behind the resident assembly. No navigation, reset,
      // welcome screen, or second assembly geometry request.
      const geometry = cached?.nucleotides?.length ? {
        nucleotides: cached.nucleotides,
        helix_axes: Array.isArray(cached.helixAxes) ? cached.helixAxes : Object.entries(cached.helixAxes ?? {}).map(([helix_id, axes]) => ({ helix_id, ...axes })),
      } : await request('/design/geometry', undefined, result.doc_id)
      resident = { assembly, doc: getDocId(), partView: captureContextPartView(store.getState()), workspacePath: getWorkspacePath?.() }
      session = result.session
      ended = false
      frame = contextFrame(instance.transform.values)
      api.switchContextDocument(result.doc_id)
      setWorkspacePath?.(null)
      setPartEditContext({ contextSession: true, name: session.part_name, save })
      await api._syncFromDesignResponse({ design: result.design, revision: result.revision, ...geometry }, { transient: true, viewState: freshContextPartView() })
      assemblyRenderer.beginEditContext(assembly, instance.id, frame.clone().invert())
      applyView(transformContextView(session.view, frame.clone().invert()))
      store.setState({ assemblyEditContext: true, activeInstanceId: null, activeClusterId: null, selection: { items: [] } })
      exitAssembly()
      await setRepresentation?.(instance.representation ?? 'full')
      setName(session.part_name)
      history.replaceState({}, '', `/?doc=${encodeURIComponent(result.doc_id)}&edit-context=1&assembly-doc=${encodeURIComponent(resident.doc ?? '__default__')}`)
      mountBanner()
      setOpacity(0.2)

    } catch (error) {
      if (resident) {
        api.switchContextDocument(resident.doc)
        assemblyRenderer.endEditContext()
        setPartEditContext(null)
        store.setState({ ...resident.partView, currentAssembly: resident.assembly })
        enterAssembly()
        store.setState({ assemblyEditContext: false })
        setWorkspacePath?.(resident.workspacePath ?? null)
        applyView(originalView)
        history.replaceState({}, '', `/?doc=${encodeURIComponent(resident.doc ?? '__default__')}`)
        banner?.remove(); banner = null; session = null; resident = null
      }
      if (pendingDoc) {
        try { await request('/design/assembly-context/discard', {}, pendingDoc) }
        catch { /* Retained isolated draft remains recoverable; never publish it. */ }
      }
      showToast(error.message, { severity: 'error' })
    }
    finally { busy = false }
  }
  function status(text) { if (banner) { const el = banner.querySelector('[data-status]'); el.textContent = text; el.hidden = !text } }
  async function save({ finish = false } = {}) {
    if (busy || !session) return false
    if (store.getState().busy) { status('Finish the active operation before saving.'); return false }
    busy = true
    status('Saving source and updating assembly…')
    try {
      await flushPresentation()
      const current = store.getState()
      const geometry = resident && current.currentGeometry?.length ? {
        design: current.currentDesign, nucleotides: current.currentGeometry,
        helix_axes: Object.entries(current.currentHelixAxes ?? {}).map(([helix_id, axes]) => ({
          helix_id, ...axes, ovhg_axes: axes.ovhgAxes ?? axes.ovhg_axes,
        })),
      } : null
      session = await request('/design/assembly-context/save', { finish, return_delta: Boolean(finish && resident),
        geometry_revision: geometry ? api.currentRevisionWatermark?.() : null })
      if (resident) resident.geometry = session.geometry_reusable ? geometry : null
      ended = finish
      status('Saved')
      return true
    } catch (error) {
      status(error.message)
      showToast(error.message, { severity: 'error' })
      return false
    } finally { busy = false }
  }
  async function leave(discard = false) {
    if (busy || !session) return
    if (!discard && !ended && !await save({ finish: true })) return
    const view = frame ? transformContextView(captureView(), frame) : session.view
    const assemblyDoc = session.assembly_doc
    try {
      if (discard && !ended) { await request('/design/assembly-context/discard', {}); ended = true }
      nadocBroadcast.emit('context-edit-ended')
      if (resident) {
        const response = session.assembly_delta
          ? mergeContextReturn(resident.assembly, session.assembly_delta)
          : await api._request('GET', '/assembly', undefined, { docId: assemblyDoc, suppressBusy: true })
        if (!response?.assembly) throw new Error('Could not restore the assembly view. Retry Return.')
        api.switchContextDocument(assemblyDoc)
        assemblyRenderer.endEditContext()
        setPartEditContext(null)
        if (resident.geometry) api.primeContextGeometry?.(response.assembly, session.target_ids, resident.geometry)
        await api._syncFromAssemblyResponse(response)
        applyView(view)
        enterAssembly()
        store.setState({ ...resident.partView, assemblyEditContext: false })
        setWorkspacePath?.(resident.workspacePath ?? null)
        setAssemblyPath(session.view.assemblyPath)
        banner?.remove(); banner = null; session = null; resident = null
        history.replaceState({}, '', `/?doc=${encodeURIComponent(assemblyDoc ?? '__default__')}`)
      } else {
        sessionStorage.setItem(`nadoc:context-return:${assemblyDoc}`, JSON.stringify({ ...view, assemblyPath: session.view.assemblyPath }))
        navigate(`/?doc=${encodeURIComponent(assemblyDoc)}&context-return=1`)
      }

    } catch (error) { status(error.message) }
  }
  function mountBanner() {
    banner = document.createElement('div')
    banner.id = 'assembly-edit-context-banner'
    banner.setAttribute('role', 'region'); banner.setAttribute('aria-label', 'Edit in assembly context')
    banner.style.cssText = 'position:fixed;top:70px;left:50%;transform:translateX(-50%);z-index:1200;background:#30291b;color:#fff2ca;border:1px solid #8d7444;border-radius:5px;padding:5px 8px;max-width:calc(100vw - 80px);font-size:12px;display:flex;align-items:center;gap:8px;box-shadow:0 2px 6px #0005'
    const title = document.createElement('strong')
    title.style.cssText = 'max-width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap'
    title.textContent = `Editing part: ${session.part_name}`
    title.title = `${session.context.assembly_name} · ${session.context.instance_name} · ${session.target_ids.length} shared instances`
    banner.append(title)
    const button = (text, action) => {
      const el = document.createElement('button'); el.textContent = text; el.type = 'button'
      el.style.cssText = 'padding:3px 8px;border:1px solid #9d8556;border-radius:3px;background:#433821;color:inherit;cursor:pointer;white-space:nowrap'
      el.onclick = action; banner.append(el)
    }
    button('Save & return', () => leave())
    button('Discard', () => leave(true))
    const label = document.createElement('label'); label.textContent = 'Assembly opacity '
    label.style.cssText = 'display:flex;align-items:center;white-space:nowrap;gap:4px'
    const slider = document.createElement('input'); slider.type = 'range'; slider.min = '0'; slider.max = '0.7'; slider.step = '0.05'; slider.value = '0.2'; slider.style.width = '70px'
    slider.setAttribute('aria-label', 'Assembly opacity')
    slider.oninput = () => setOpacity(Number(slider.value))
    label.append(slider); banner.append(label)
    const state = document.createElement('span'); state.dataset.status = ''; state.setAttribute('aria-live', 'polite'); state.hidden = true
    banner.append(state); document.body.append(banner)

    document.getElementById('mode-indicator').textContent = `EDITING PART — ${session.part_name}`
    document.title = `NADOC — ${session.part_name} · in ${session.context.assembly_name}`
  }
  function setOpacity(opacity) {
    if (resident) { assemblyRenderer.setContextOpacity(opacity); return }
    ghost?.root.traverse(object => {
      for (const material of [].concat(object.material ?? [])) {
        material.transparent = true; material.opacity = opacity; material.depthWrite = false
      }
    })
    if (ghost) ghost.root.visible = opacity > 0
  }
  async function boot() {
    const retainedDraft = params.get('context-draft')
    if (retainedDraft) {
      const assemblyDoc = getDocId() ?? '__default__'
      history.replaceState({}, '', `/?doc=${encodeURIComponent(assemblyDoc)}`)
      showToast('The previous part-editing session expired. Any retained draft can be opened separately.', {
        severity: 'warning',
        action: { label: 'Open draft', onClick: () => navigate(`/?doc=${encodeURIComponent(retainedDraft)}&edit-context=1&assembly-doc=${encodeURIComponent(assemblyDoc)}&recover-draft=1`) },
      })
    }

    if (params.has('context-return')) {
      const view = JSON.parse(sessionStorage.getItem(`nadoc:context-return:${getDocId()}`) ?? 'null')
      await api.getAssembly(); enterAssembly()
      // A part-tool column can consume the saved sidebar width budget. Make
      // room for the assembly tree before focusing it on the return handoff.
      for (const item of rightSidebar?.getInstances?.() ?? []) if (item.type !== 'assembly') rightSidebar.close(item.id)
      rightSidebar?.open('assembly')
      setAssemblyPath(view?.assemblyPath ?? null); applyView(view)
      history.replaceState({}, '', `/?doc=${encodeURIComponent(getDocId())}`)
      return true
    }
    if (!params.has('edit-context')) return false
    try {
      session = await request('/design/assembly-context')
      resetPart()
      setPartEditContext({ contextSession: true, name: session.part_name, save })
      await api.getDesign(); await api.getGeometry()
      setName(session.part_name); revealPart(); mountBanner(); status('Loading assembly context…')
      const data = await api._request('GET', '/assembly')
      const assembly = api._expandV2Assembly(data.assembly)
      const primary = assembly.instances.find(i => i.id === session.context.primary_instance_id)
      frame = contextFrame(primary.transform.values)
      assembly.instances = assembly.instances.filter(i => i.id !== primary.id)
      assembly.instances.forEach(i => { i.visible = true })
      const root = new THREE.Group(); root.name = 'assembly-edit-context'
      root.matrix.copy(frame.clone().invert()); root.matrixAutoUpdate = false; scene.add(root)
      const contextStore = { getState: () => ({ ...store.getState(), currentAssembly: assembly, assemblyActive: true }), subscribe: () => () => {} }
      const renderer = initAssemblyRenderer(root, contextStore, api)
      ghost = { root, renderer }
      await renderer.rebuild(assembly)
      renderer.applyGroupVisibilityOverlay(session.context.instances.filter(i => i.visible === false).map(i => i.instance_id))
      setOpacity(0.2)
      applyView(transformContextView(session.view, frame.clone().invert()))
      status(session.dirty ? 'Draft changes · source unchanged until Save' : 'Source unchanged until Save')
      return true
    } catch (error) {
      // An expired in-memory session is expected after a server restart. Let
      // normal Welcome startup run without reopening the expired editor.
      // Do not discard, publish, or claim durability for the isolated draft.
      if (!session && error.status === 409 && params.has('assembly-doc') && !params.has('recover-draft')) {
        const assemblyDoc = params.get('assembly-doc') || '__default__'
        const draft = params.get('doc') ?? getDocId()
        replaceLocation(`/?doc=${encodeURIComponent(assemblyDoc)}&context-draft=${encodeURIComponent(draft ?? '')}`)
        return true
      }
      console.error('Assembly context could not open:', error)
      status(error.message)
      if (!banner) {
        revealPart()
        const recovery = document.createElement('div')
        recovery.id = 'assembly-context-recovery'
        recovery.style.cssText = 'position:fixed;top:90px;left:25%;right:25%;padding:16px;background:#30291b;color:white;z-index:1200;border:1px solid #8d7444;border-radius:5px'
        const message = document.createElement('p'); message.textContent = error.message
        const recover = document.createElement('button'); recover.textContent = 'Open retained part draft'
        recover.onclick = async () => {
          const result = await api.getDesign()
          if (!result?.design) { message.textContent = 'No retained draft was found. Open the source from the Library.'; return }
          try { await request('/design/assembly-context/recover', {}) }
          catch (error) { message.textContent = error.message; return }
          await api.getGeometry(); setName(result.design.metadata.name)
          setPartEditContext(null); session = null; recovery.remove()
          history.replaceState({}, '', `/?doc=${encodeURIComponent(getDocId())}`)
        }
        const back = document.createElement('button'); back.textContent = 'Return to assembly'
        back.onclick = () => navigate(`/?doc=${encodeURIComponent(params.get('assembly-doc') ?? '__default__')}&context-return=1`)
        for (const button of [recover, back]) button.style.cssText = 'margin-right:8px;padding:4px 8px;border:1px solid #9d8556;border-radius:3px;background:#433821;color:inherit;cursor:pointer'
        recovery.append(message, recover, back); document.body.append(recovery)
      }
      showToast(error.message, { severity: 'error', duration: 12000 }); return true
    }
  }
  const unsubscribe = store.subscribe((next, prev) => {
    if (session && next.currentDesign !== prev.currentDesign) status('')
  })
  function dispose() {
    setPartEditContext?.(null)
    if (banner && new URLSearchParams(location.search).has('edit-context')) history.replaceState({}, '', `/?doc=${encodeURIComponent(getDocId())}`)
    unsubscribe?.(); if (resident) { assemblyRenderer.endEditContext(); assemblyRenderer.dispose(); store.setState({ assemblyEditContext: false }) }
    ghost?.renderer.dispose(); ghost?.root.removeFromParent(); banner?.remove()
    ghost = null; banner = null; session = null; resident = null
  }
  window.addEventListener('nadoc:document-reset', () => { if (banner) dispose() })
  return { enter, boot, save, leave, dispose }
}
