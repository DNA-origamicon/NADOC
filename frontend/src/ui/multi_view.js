import * as THREE from 'three'
import { makeViewportControls, attachNavigationGestures, applyNavigationPreferences } from '../viewer/navigation_controls.js'
import { readPreferences, SETTINGS_EVENT } from '../settings/preferences.js'
import { axisSegments } from '../scene/multiscale_nav.js'
import { navigationDesign } from '../scene/reference_navigation.js'
import { mountDifferenceHighlights } from '../scene/multi_view_differences.js'
import { COLORING_LABELS, supportedColoringSet } from '../scene/coloring_modes.js'
import { showToast } from './toast.js'
import './multi_view.css'
import { mountMultiViewSelection } from './multi_view_selection.js'

export const MULTI_VIEW_REPRESENTATIONS = [
  ['hull-prism', 'Hull Prism'], ['cylinders', 'Cylinders'], ['beads', 'Beads'], ['full', 'Full'],
  ['surface', 'Surface'], ['vdw', 'VDW / Space-fill'], ['ballstick', 'Ball & Stick'], ['stick', 'Stick'],
  ['mrdna-coarse', 'mrDNA Coarse'], ['mrdna-fine', 'mrDNA Fine'],
  ['oxdna', 'oxDNA'],
]

/** CSS-pixel panel rectangles, measured from bottom-left for WebGL. */
export function multiViewRects(count, width, height) {
  const halfW = Math.floor(width / 2), halfH = Math.floor(height / 2)
  if (count === 2) return [{ x: 0, y: 0, w: halfW, h: height }, { x: halfW, y: 0, w: width - halfW, h: height }]
  if (count === 3) return [
    { x: 0, y: 0, w: halfW, h: height },
    { x: halfW, y: halfH, w: width - halfW, h: height - halfH },
    { x: halfW, y: 0, w: width - halfW, h: halfH },
  ]
  return [
    { x: 0, y: halfH, w: halfW, h: height - halfH }, { x: halfW, y: halfH, w: width - halfW, h: height - halfH },
    { x: 0, y: 0, w: halfW, h: halfH }, { x: halfW, y: 0, w: width - halfW, h: halfH },
  ]
}

function layoutIcon(count) {
  const cells = count === 2 ? '<i></i><i></i>' : count === 3 ? '<i class="wide"></i><i></i><i></i>' : '<i></i><i></i><i></i><i></i>'
  return `<span class="mv-layout-icon mv-layout-icon--${count}" aria-hidden="true">${cells}</span>`
}

export function cloneMultiScene(scene) {
  const copy = (source, existing = null) => {
    // Controls require their live owner and cannot be reconstructed by clone().
    if (source.isTransformControlsRoot) return null
    // Box3Helper inherits Object3D.copy(), which does not copy its required box.
    // Even a hidden helper updates its matrix during framing and rendering.
    const target = existing ?? (source.type === 'Box3Helper'
      ? new THREE.Box3Helper(source.box.clone()).copy(source, false)
      : source.clone(false))
    if (source.geometry) target.geometry = source.geometry.clone()
    if (Array.isArray(source.material)) target.material = source.material.map(material => material.clone())
    else if (source.material) target.material = source.material.clone()
    // clone() omits shader callbacks; preserve trusted render behavior in each pane.
    const src = Array.isArray(source.material) ? source.material : [source.material]
    const dst = Array.isArray(target.material) ? target.material : [target.material]
    dst.forEach((m, i) => { if (m && src[i]) { m.onBeforeCompile = src[i].onBeforeCompile; m.customProgramCacheKey = src[i].customProgramCacheKey } })
    target.onAfterRender = source.onAfterRender
    // Some helpers (e.g. ArrowHelper) construct and copy their own children even
    // with recursive=false. Keep those owned references without duplicating them.
    const existingChildren = [...target.children]
    for (const [i, child] of source.children.entries()) {
      const clonedChild = copy(child, existingChildren[i])
      if (clonedChild && clonedChild.parent !== target) target.add(clonedChild)
    }
    return target
  }
  return copy(scene)
}

export function disposeMultiScene(scene) {
  if (scene?.disposeVisualization) { scene.disposeVisualization(); return }
  scene?.traverse?.(obj => {
    obj.geometry?.dispose?.()
    const materials = Array.isArray(obj.material) ? obj.material : [obj.material]
    for (const material of materials) material?.dispose?.()
  })
}

/** Hull-Audit-style bounds: rendered molecular geometry only, not viewport tools. */
export function multiViewContentBounds(root) {
  if (root?.visualizationBounds) return root.visualizationBounds.clone().applyMatrix4(root.matrix)
  const box = new THREE.Box3()
  const childBox = new THREE.Box3()
  root?.updateMatrixWorld?.(true)
  const traverse = root?.traverseVisible?.bind(root) ?? root?.traverse?.bind(root)
  traverse?.(obj => {
    let ancestor = obj
    while (ancestor && ancestor !== root) {
      if (ancestor.isAxesHelper || ancestor.type === 'AxesHelper' ||
          ancestor.isArrowHelper || ancestor.type === 'ArrowHelper' ||
          ancestor.isGridHelper || ancestor.type === 'GridHelper' ||
          ancestor.isTransformControlsRoot || ancestor.userData?.isGizmo ||
          ancestor.userData?.overlay || ancestor.userData?.helper) return
      ancestor = ancestor.parent
    }
    if (!obj.geometry || !(obj.isMesh || obj.isLine || obj.isPoints || obj.isSprite)) return
    // Diagnostic/tool overlays are intentionally outside the molecular framing,
    // matching Hull Audit, whose fit root contains only the audited hull mesh.
    if (obj.isInstancedMesh) {
      if (!obj.count) return
      obj.computeBoundingBox()
      childBox.copy(obj.boundingBox).applyMatrix4(obj.matrixWorld)
      box.union(childBox); return
    }
    if (!obj.geometry.boundingBox) obj.geometry.computeBoundingBox?.()
    if (!obj.geometry.boundingBox) return
    childBox.copy(obj.geometry.boundingBox).applyMatrix4(obj.matrixWorld)
    box.union(childBox)
  })
  return box
}

/** Arithmetic centroid of the design's nucleotide positions (world-pose geometry). */
export function multiViewDesignCentroid(state, fallback = new THREE.Vector3()) {
  // Assembly geometry is placed by per-instance transforms, so the active part's
  // nucleotide centroid is not the assembly centroid. Use rendered bounds there.
  if (state?.assemblyActive) return fallback.clone()
  const sum = new THREE.Vector3()
  let count = 0
  for (const nucleotide of state?.currentGeometry ?? []) {
    const position = nucleotide.axis_position ?? nucleotide.backbone_position ?? nucleotide.base_position
    if (!Array.isArray(position) || position.length < 3 || position.some(value => !Number.isFinite(Number(value)))) continue
    sum.add(new THREE.Vector3(Number(position[0]), Number(position[1]), Number(position[2])))
    count++
  }
  return count ? sum.divideScalar(count) : fallback.clone()
}

export function initMultiView({ document, scene, camera, renderer, canvas, store,
  controls, setRenderFn, resetRenderFn, setRepresentation, setColoringMode, buildAssemblyScene, comparisonSource, getOrbitMode = () => 'multiscale' }) {
  const host = document?.getElementById('right-multi-view-body')
  if (!host) return null
  let activePanel = 0, navigationMode = getOrbitMode(), highlightDifferences = false
  let clearHighlights = () => {}
  const viewportGrid = document.createElement('div')
  viewportGrid.className = 'mv-viewport-grid'
  canvas.parentElement?.append(viewportGrid)
  let count = 1, generation = 0
  let savedCamera = null
  let needsFit = false
  let syncingControls = false
  let savedControlsEnabled = true
  const panels = Array.from({ length: 4 }, (_, i) => ({
    representation: ['hull-prism', 'cylinders', 'mrdna-fine', 'full'][i],
    coloring: 'strand', renderScene: null, loadoutId: '', instanceId: '', position: null, selectionControls: null, error: null,
    camera: new THREE.PerspectiveCamera(camera.fov, 1, 0.01, 10000), controls: null,
  }))
  const buttons = document.createElement('div'); buttons.className = 'mv-layout-buttons'
  for (const n of [2, 3, 4]) {
    const button = document.createElement('button')
    button.type = 'button'; button.className = 'mv-layout-btn'; button.dataset.count = String(n)
    button.title = `Split into ${n} synchronized panels`; button.setAttribute('aria-label', button.title)
    button.innerHTML = layoutIcon(n); button.addEventListener('click', () => activate(count === n ? 1 : n)
      .catch(error => showToast(error.message, { severity: 'error' })))
    buttons.append(button)
  }
  host.append(buttons)
  const differenceLabel = document.createElement('label')
  const differenceToggle = document.createElement('input')
  differenceToggle.type = 'checkbox'; differenceToggle.className = 'mv-highlight-differences'
  differenceToggle.disabled = !comparisonSource
  differenceLabel.append(differenceToggle, ' Highlight differences'); host.append(differenceLabel)
  const differenceStatus = document.createElement('div'); differenceStatus.className = 'mv-difference-status'; differenceStatus.setAttribute('role', 'status'); host.append(differenceStatus)
  differenceToggle.addEventListener('change', () => { highlightDifferences = differenceToggle.checked; requestRebuild() })
  const hint = document.createElement('div'); hint.className = 'mv-sidebar-hint'; hint.textContent = 'Choose a layout, then configure each view in the viewport.'; host.append(hint)

  const reportError = error => showToast(error.message, { severity: 'error' })
  const requestRebuild = () => { void rebuild().catch(reportError) }

  function renderControls() {
    for (const panel of panels) { panel.detachBindings?.(); panel.controls?.dispose?.(); panel.controls = null; panel.selectionControls?.dispose(); panel.selectionControls = null }
    viewportGrid.replaceChildren()
    if (count === 1) return
    for (let i = 0; i < count; i++) {
      const panel = document.createElement('div'); panel.className = 'mv-viewport-panel'; panel.dataset.panel = String(i + 1)
      panel.addEventListener('pointerdown', () => { activePanel = i }, true)
      panel.addEventListener('wheel', () => { activePanel = i }, { capture: true, passive: true })
      panel.dataset.ready = panels[i].renderScene ? 'true' : 'false'
      const row = document.createElement('div'); row.className = 'mv-panel-head'
      const label = document.createElement('span'); label.className = 'mv-panel-label'; label.textContent = `${i + 1}`
      const repr = document.createElement('select'); repr.className = 'mv-representation'; repr.title = `Panel ${i + 1} representation`
      for (const [value, text] of MULTI_VIEW_REPRESENTATIONS) {
        const option = document.createElement('option'); option.value = value; option.textContent = text; repr.append(option)
      }
      repr.value = panels[i].representation
      const coloring = document.createElement('select'); coloring.className = 'mv-coloring'; coloring.title = `Panel ${i + 1} coloring`
      const fillColors = () => {
        coloring.replaceChildren()
        const modes = [...supportedColoringSet(repr.value, !!store.getState().assemblyActive)]
        if (!modes.length) {
          const option = document.createElement('option'); option.value = ''; option.textContent = 'Not available'; coloring.append(option)
        }
        for (const mode of modes) {
          const option = document.createElement('option'); option.value = mode; option.textContent = COLORING_LABELS[mode] ?? mode; coloring.append(option)
        }
        coloring.disabled = !modes.length
        coloring.value = modes.includes(panels[i].coloring) ? panels[i].coloring : (modes[0] ?? '')
        panels[i].coloring = coloring.value
      }
      fillColors()
      repr.addEventListener('change', () => { panels[i].representation = repr.value; fillColors(); requestRebuild() })
      coloring.addEventListener('change', () => { panels[i].coloring = coloring.value; requestRebuild() })
      const loading = document.createElement('span'); loading.className = 'mv-panel-loading'; loading.textContent = 'Loading…'
      row.append(label, repr, coloring, loading)
      if (comparisonSource && count > 1) panels[i].selectionControls = mountMultiViewSelection({
        document, row, panel: panels[i], index: i, store, source: comparisonSource,
        onChange: requestRebuild, onError: reportError,
      })
      panel.append(row); viewportGrid.append(panel)
      panels[i].camera.position.copy(camera.position)
      panels[i].camera.quaternion.copy(camera.quaternion)
      panels[i].camera.up.copy(camera.up)
      panels[i].camera.fov = camera.fov
      panels[i].camera.near = camera.near; panels[i].camera.far = camera.far
      const surface = document.createElement('div'); surface.className = 'mv-navigation-surface'
      panel.append(surface)
      panels[i].surface = surface
      installNavigation(i)
      for (const eventName of ['pointerdown', 'wheel']) {
        row.addEventListener(eventName, event => event.stopPropagation())
      }
    }
  }

  function installNavigation(i) {
    const panel = panels[i]
    const target = panel.controls?.target.clone() ?? controls.target.clone()
    panel.detachBindings?.(); panel.controls?.dispose()
    panel.detachBindings = attachNavigationGestures(panel.surface, () => panel.controls, panel.camera, readPreferences)
    panel.controls = makeViewportControls(panel.camera, panel.surface, target, navigationMode,
      () => panel.renderScene?.navigationSegments ?? axisSegments(navigationDesign(store.getState())))
    applyNavigationPreferences(panel.controls, readPreferences())
    panel.controls.addEventListener('change', () => syncPanelNavigation(i))
  }
  const refreshPreferences = () => {
    for (const panel of panels) if (panel.controls) applyNavigationPreferences(panel.controls, readPreferences())
  }
  globalThis.window?.addEventListener(SETTINGS_EVENT, refreshPreferences)

  function syncPanelNavigation(sourceIndex) {
    if (syncingControls || count === 1) return
    syncingControls = true
    const source = panels[sourceIndex]
    camera.position.copy(source.camera.position)
    camera.quaternion.copy(source.camera.quaternion)
    camera.up.copy(source.camera.up)
    controls.target.copy(source.controls.target)
    for (let i = 0; i < count; i++) {
      if (i === sourceIndex) continue
      panels[i].camera.position.copy(source.camera.position)
      panels[i].camera.quaternion.copy(source.camera.quaternion)
      panels[i].camera.up.copy(source.camera.up)
      panels[i].controls.target.copy(source.controls.target)
      panels[i].controls.update()
    }
    syncingControls = false
  }

  let rebuildFlight = Promise.resolve(), refreshTimer = null, sourceDirty = false
  async function build(mine) {
    clearHighlights(); clearHighlights = () => {}
    for (const panel of panels) { disposeMultiScene(panel.renderScene); panel.renderScene = null }
    for (const element of viewportGrid.querySelectorAll('.mv-viewport-panel')) element.dataset.ready = 'false'
    for (let i = 0; i < count; i++) {
      panels[i].error = null
      try {
        const selectedSource = comparisonSource && (highlightDifferences || panels[i].loadoutId || panels[i].position != null || panels[i].instanceId)
        const assemblyMode = store.getState().assemblyActive && buildAssemblyScene
        const rendered = selectedSource ? await comparisonSource.build({ ...panels[i], includeComparison: highlightDifferences }) : assemblyMode ? await buildAssemblyScene(panels[i].representation, panels[i].coloring) : null
        if (mine !== generation || count === 1) { disposeMultiScene(rendered); return }
        const available = (selectedSource || assemblyMode) ? true : await setRepresentation(panels[i].representation)
        if (available === false) {
          panels[i].renderScene = new THREE.Scene()
          const element = viewportGrid.querySelector(`.mv-viewport-panel[data-panel="${i + 1}"]`)
          const loading = element?.querySelector('.mv-panel-loading')
          if (loading) loading.textContent = 'Unavailable'
          if (element) element.dataset.ready = 'unavailable'
          continue
        }
        if (!selectedSource && !assemblyMode && panels[i].coloring) setColoringMode(panels[i].coloring)
        await Promise.resolve()
        if (mine !== generation || count === 1) { disposeMultiScene(rendered); return }
        panels[i].renderScene = rendered ?? cloneMultiScene(scene)
        // Molecular Audit frames the inspected geometry once, then synchronizes
        // navigation. Do the same from the first completed panel.
        if (needsFit) {
          const box = multiViewContentBounds(panels[i].renderScene)
          if (!box.isEmpty()) {
            const boundsCenter = box.getCenter(new THREE.Vector3())
            const center = selectedSource ? boundsCenter : multiViewDesignCentroid(store.getState(), boundsCenter)
            const radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1)
            const width = canvas.clientWidth || canvas.parentElement?.clientWidth || 1
            const height = canvas.clientHeight || canvas.parentElement?.clientHeight || 1
            const aspect = Math.min(...multiViewRects(count, width, height).map(rect => rect.w / Math.max(rect.h, 1)))
            const halfFov = Math.atan(Math.tan(THREE.MathUtils.degToRad(panels[0].camera.fov / 2)) * Math.min(1, aspect))
            const distance = radius / Math.sin(halfFov) * 1.1
            controls.target.copy(center)
            camera.position.copy(center).add(
              new THREE.Vector3(1, 0.75, 1).normalize().multiplyScalar(distance),
            )
            camera.near = Math.max(0.01, radius / 100)
            camera.far = Math.max(1000, radius * 20)
            camera.updateProjectionMatrix(); controls.update()
            for (let panelIndex = 0; panelIndex < count; panelIndex++) {
              const panel = panels[panelIndex]
              panel.camera.position.copy(camera.position)
              panel.camera.quaternion.copy(camera.quaternion)
              panel.camera.up.copy(camera.up)
              panel.camera.near = camera.near; panel.camera.far = camera.far
              panel.controls?.target.copy(center); panel.controls?.update()
            }
            needsFit = false
          }
        }
        const element = viewportGrid.querySelector(`.mv-viewport-panel[data-panel="${i + 1}"]`)
        const loading = element?.querySelector('.mv-panel-loading')
        if (loading) loading.textContent = 'Loading…'
        if (element) element.dataset.ready = 'true'
      } catch (error) {
        if (mine !== generation || count === 1) return
        panels[i].error = error
        panels[i].renderScene = new THREE.Scene()
        const element = viewportGrid.querySelector(`.mv-viewport-panel[data-panel="${i + 1}"]`)
        if (element) {
          element.dataset.ready = 'error'
          element.querySelector('.mv-panel-loading').textContent = error.message
        }
      }
    }
  }

  function updateHighlights() {
    clearHighlights(); clearHighlights = () => {}
    differenceStatus.textContent = ''
    if (!highlightDifferences || count <= 1) return
    if (panels.slice(0, count).some(p => p.error || !p.renderScene?.comparisonGeometry)) {
      differenceStatus.textContent = 'Differences unavailable: a comparison state could not be loaded.'; return
    }
    const result = mountDifferenceHighlights(panels.slice(0, count).map(p => p.renderScene))
    clearHighlights = result.dispose
    differenceStatus.textContent = result.summary
  }

  function rebuild() {
    const mine = ++generation
    sourceDirty = true
    differenceStatus.textContent = highlightDifferences && count > 1 ? 'Comparing geometry…' : ''
    clearHighlights(); clearHighlights = () => {}
    for (const panel of panels) { disposeMultiScene(panel.renderScene); panel.renderScene = null }
    for (const element of viewportGrid.querySelectorAll('.mv-viewport-panel')) {
      element.dataset.ready = 'false'
      element.querySelector('.mv-panel-loading').textContent = 'Loading…'
    }
    rebuildFlight = rebuildFlight.catch(() => {}).then(async () => {
      if (mine !== generation || count <= 1) return
      await build(mine)
      if (mine === generation) { sourceDirty = false; updateHighlights() }
    })
    return rebuildFlight
  }
  const unsubscribe = store.subscribe?.((next, previous) => {
    if (count <= 1 || !['currentDesign', 'currentGeometry', 'currentHelixAxes', 'currentAssembly', 'assemblyActive'].some(k => next[k] !== previous[k])) return
    const documentChanged = next.assemblyActive !== previous.assemblyActive ||
      (next.assemblyActive ? next.currentAssembly?.id !== previous.currentAssembly?.id : next.currentDesign?.id !== previous.currentDesign?.id)
    if (documentChanged) {
      for (const panel of panels) { panel.instanceId = ''; panel.loadoutId = ''; panel.position = null }
      renderControls()
    } else for (const panel of panels) void panel.selectionControls?.refresh().catch(reportError)
    sourceDirty = true; generation++; clearTimeout(refreshTimer)
    refreshTimer = setTimeout(requestRebuild, 250)
  })

  function renderMulti() {
    if (navigationMode !== getOrbitMode()) {
      navigationMode = getOrbitMode()
      for (let i = 0; i < count; i++) installNavigation(i)
    }
    controls.enabled = false
    for (let i = 0; i < count; i++) panels[i].controls?.handleResize?.()
    panels[activePanel].controls?.update()
    const width = canvas.clientWidth || canvas.parentElement?.clientWidth || 1
    const height = canvas.clientHeight || canvas.parentElement?.clientHeight || 1
    renderer.setScissorTest(true)
    for (const [i, r] of multiViewRects(count, width, height).entries()) {
      const panelCamera = panels[i].camera
      panelCamera.near = camera.near
      panelCamera.far = camera.far
      panelCamera.aspect = r.w / Math.max(r.h, 1)
      panelCamera.updateProjectionMatrix()
      renderer.setViewport(r.x, r.y, r.w, r.h)
      renderer.setScissor(r.x, r.y, r.w, r.h)
      if (panels[i].renderScene) renderer.render(panels[i].renderScene, panelCamera)
      else { renderer.setClearColor?.(scene.background ?? 0x0d1117); renderer.clear?.() }
    }
    renderer.setScissorTest(false)
  }

  async function activate(next) {
    if (next > 1) {
      const waits = []
      globalThis.window?.dispatchEvent(new CustomEvent('nadoc:comparison-mode', { detail: { mode: 'multi-view', waits } }))
      await Promise.all(waits)
    }
    const previousCount = count
    count = next
    activePanel = Math.min(activePanel, count - 1)
    viewportGrid.dataset.count = count > 1 ? String(count) : ''
    for (const button of buttons.children) {
      const active = Number(button.dataset.count) === count
      button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active))
    }
    renderControls()
    if (count === 1) {
      clearTimeout(refreshTimer); sourceDirty = false; differenceStatus.textContent = ''
      generation++; resetRenderFn(); renderer.setScissorTest(false)
      clearHighlights(); clearHighlights = () => {}
      for (const panel of panels) { disposeMultiScene(panel.renderScene); panel.renderScene = null }
      const width = canvas.clientWidth || canvas.parentElement?.clientWidth || 1
      const height = canvas.clientHeight || canvas.parentElement?.clientHeight || 1
      renderer.setViewport(0, 0, width, height)
      if (savedCamera) {
        camera.position.fromArray(savedCamera.position)
        camera.up.fromArray(savedCamera.up)
        camera.fov = savedCamera.fov
        camera.near = savedCamera.near
        camera.far = savedCamera.far
        controls.target.fromArray(savedCamera.target)
        savedCamera = null
      }
      camera.aspect = width / height; camera.updateProjectionMatrix(); controls.update()
      controls.enabled = savedControlsEnabled
      if (!store.getState().assemblyActive) {
        await setRepresentation(panels[0].representation)
        if (panels[0].coloring) setColoringMode(panels[0].coloring)
      }
    } else {
      if (previousCount !== count) needsFit = true
      if (!savedCamera) {
        savedCamera = {
          position: camera.position.toArray(), target: controls.target.toArray(), up: camera.up.toArray(),
          fov: camera.fov, near: camera.near, far: camera.far,
        }
        savedControlsEnabled = controls.enabled
      }
      controls.enabled = false
      setRenderFn(renderMulti); await rebuild()
    }
  }

  renderControls()
  const exclusiveMode = event => {
    if (!['multi-overlay', 'transform-history'].includes(event.detail?.mode) || count <= 1) return
    const closing = activate(1)
    event.detail?.waits?.push(closing)
  }
  globalThis.window?.addEventListener('nadoc:comparison-mode', exclusiveMode)
  async function configure({ count: nextCount = count, representations = [], colorings = [], sources = [] } = {}) {
    for (let i = 0; i < panels.length; i++) {
      if (representations[i]) panels[i].representation = representations[i]
      if (colorings[i] !== undefined) panels[i].coloring = colorings[i]
      if (sources[i]) {
        panels[i].loadoutId = sources[i].loadoutId || ''
        panels[i].instanceId = sources[i].instanceId || ''
        panels[i].position = sources[i].position ?? null
      }
    }
    await activate(Math.min(4, Math.max(1, Number(nextCount) || 1)))
    return panels.slice(0, count).map(panel => ({ representation: panel.representation, coloring: panel.coloring }))
  }

  return { activate, configure, getCount: () => count, panels,
    getBroadcastView() {
      if (count <= 1) return null
      const panel = panels[activePanel]
      if (panel.error) throw panel.error
      if (sourceDirty || !panel.renderScene || !panel.controls) throw Object.assign(new Error('Waiting for the active multi-view pane to finish loading'), { code: 'VIEW_NOT_READY' })
      return { controls: panel.controls, scene: panel.renderScene, camera: panel.camera, pose: { position: panel.camera.position.toArray(),
        target: panel.controls.target.toArray(), up: panel.camera.up.toArray(), fov: panel.camera.fov, orbitMode: navigationMode },
        view: { coloring: panel.coloring, representation: panel.representation }, pane: activePanel + 1 }
    }, dispose: () => {
    unsubscribe?.(); clearTimeout(refreshTimer)
    globalThis.window?.removeEventListener('nadoc:comparison-mode', exclusiveMode)
    globalThis.window?.removeEventListener(SETTINGS_EVENT, refreshPreferences)
    void activate(1).catch(reportError); viewportGrid.remove()
  } }
}
