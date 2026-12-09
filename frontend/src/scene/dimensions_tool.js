import { bindDimensionPicking, pickDimension } from './dimension_picking.js'
import { beforeSceneRender } from './before_scene_render.js'
import { dimensionLayout } from './dimension_layout.js'
import { dimensionExtremes, assemblyElementBases } from './selection_dimensions.js'
/**
 * CAD-style Dimensions tool.
 *
 * Parts measure the last two nucleotide anchors selected by SelectionManager.
 * Assemblies expose two independent translation gizmos. Recorded dimensions are
 * frozen world-space snapshots while the live dimension remains editable.
 */
import { initDimensionPersistence } from './dimension_persistence.js'
import * as THREE from 'three'
import { TransformControls } from 'three/addons/controls/TransformControls.js'
import { getSectionCollapsed, setSectionCollapsed } from '../ui/section_collapse_state.js'
import { icon } from '../ui/primitives/icon.js'

const LIVE_COLOR = 0x00e5ff
const RECORDED_COLOR = 0x58a6ff
const SELECTED_COLOR = 0xffd166

export function dimensionDistance(a, b) {
  return a && b ? a.distanceTo(b) : null
}

function _disposeMaterial(material) {
  if (!material) return
  for (const mat of Array.isArray(material) ? material : [material]) {
    mat.map?.dispose?.()
    mat.dispose?.()
  }
}

function _makeLabel(text, color) {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 64
  const ctx = canvas.getContext?.('2d')
  if (!ctx) return { sprite: null, setText() {}, setColor() {}, dispose() {} }
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false })
  const sprite = new THREE.Sprite(material)
  sprite.renderOrder = 1001
  sprite.scale.set(5.6, 1.4, 1)

  let currentText = text
  function setText(next) {
    currentText = next
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    ctx.fillStyle = 'rgba(10,18,30,.88)'
    ctx.strokeStyle = color
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.roundRect?.(2, 2, 252, 60, 10)
    if (ctx.roundRect) { ctx.fill(); ctx.stroke() }
    else { ctx.fillRect(2, 2, 252, 60); ctx.strokeRect(2, 2, 252, 60) }
    ctx.fillStyle = color
    ctx.font = '600 25px sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(next, 128, 33)
    texture.needsUpdate = true
  }
  setText(text)
  return {
    sprite,
    setText,
    setColor(next) { color = next; setText(currentText) },
    dispose() { texture.dispose(); material.dispose() },
  }
}

function _makeVisual(scene, a, b, colorHex) {
  const root = new THREE.Group()
  root.userData.isDimension = true
  root.userData.dimensionSelected = false
  const geometry = new THREE.BufferGeometry().setFromPoints(Array.from({ length: 10 }, () => new THREE.Vector3()))
  const material = new THREE.LineBasicMaterial({
    color: colorHex, linewidth: 2, depthTest: false, transparent: true, opacity: 0.95,
  })
  const line = new THREE.LineSegments(geometry, material)
  line.renderOrder = 1000
  line.frustumCulled = false
  root.add(line)

  const cssColor = `#${colorHex.toString(16).padStart(6, '0')}`
  const label = _makeLabel(`${a.distanceTo(b).toFixed(3)} nm`, cssColor)
  if (label.sprite) root.add(label.sprite)
  scene.add(root)

  function update(nextA, nextB) {
    const distance = nextA.distanceTo(nextB)
    label.sprite?.position.copy(nextA).add(nextB).multiplyScalar(0.5)
    label.setText(`${distance.toFixed(3)} nm`)
    return distance
  }
  update(a, b)

  return {
    root,
    update,
    layout(row, camera, width, height) {
      // Keep the offset rails at the model's depth, not beside the camera's
      // near plane where a delayed upload magnifies panning and float error.
      const depth = (row.worldA.clone().project(camera).z + row.worldB.clone().project(camera).z) / 2
      const world = (x, y) => new THREE.Vector3(x / width * 2 - 1, 1 - y / height * 2, depth).unproject(camera)
      const ra = world(row.railA, row.railY), rb = world(row.railB, row.railY)
      const points = [row.worldA, ra, ra, rb, rb, row.worldB,
        world(row.railA, row.railY - 4), world(row.railA, row.railY + 4),
        world(row.railB, row.railY - 4), world(row.railB, row.railY + 4)]
      const pos = geometry.getAttribute('position')
      points.forEach((point, index) => pos.setXYZ(index, point.x, point.y, point.z))
      pos.needsUpdate = true
      if (label.sprite) {
        label.sprite.position.copy(world(row.label.x, row.label.y))
        label.sprite.scale.set(world(row.labelWidth, 0).distanceTo(world(0, 0)),
          world(0, row.labelHeight).distanceTo(world(0, 0)), 1)
        label.sprite.frustumCulled = false
        label.sprite.updateMatrixWorld()
      }
    },
    setSelected(selected) {
      if (root.userData.dimensionSelected === selected) return
      const color = selected ? SELECTED_COLOR : colorHex
      material.color.setHex(color)
      label.setColor(`#${color.toString(16).padStart(6, '0')}`)
      root.userData.dimensionSelected = selected
    },
    setVisible(visible) { root.visible = visible },
    dispose() {
      root.parent?.remove(root)
      geometry.dispose()
      material.dispose()
      label.dispose()
    },
  }
}

function _anchorLabel(anchor, fallback) {
  const nuc = anchor?.nuc
  if (!nuc) return fallback
  const strand = nuc.strand_id ? String(nuc.strand_id).slice(0, 12) : 'base'
  return `${strand} · ${nuc.bp_index ?? '?'}${nuc.direction === 'reverse' ? 'R' : 'F'}`
}

export function initDimensionsTool({
  scene, camera, canvas, controls, store, selectionManager, assemblyRenderer, rightSidebar,
  persistence = null, showToast = () => {},
}) {
  const section = document.getElementById('dimensions-section')
  const heading = document.getElementById('dimensions-heading')
  const body = document.getElementById('dimensions-body')
  const arrow = document.getElementById('dimensions-arrow')
  const hint = document.getElementById('dimensions-hint')
  const list = document.getElementById('dimensions-list')
  const textSize = document.getElementById('dimensions-text-size')
  const textSizeValue = document.getElementById('dimensions-text-size-value')
  const recordButton = document.getElementById('dimensions-record')
  const recordWrap = document.getElementById('dimensions-record-wrap')
  const clearButton = document.getElementById('dimensions-clear')
  if (!section || !heading || !body || !list) return null

  let collapsed = getSectionCollapsed('right', 'dimensions-section', true)
  let live = null
  let pending = null
  let records = []
  let nextId = 1
  let assemblyHandles = null
  let disposed = false
  let layoutSignature = null
  let selectedId = null, layoutRows = [], lastCamera = camera
  let textScale = 1
  try {
    const value = Number(localStorage.getItem('nadoc.dimensionTextSize'))
    if (value >= 75 && value <= 250) textScale = value / 100
  } catch { /* Preferences are optional when browser storage is unavailable. */ }
  function updateTextSize() {
    if (textSize) textSize.value = String(Math.round(textScale * 100))
    if (textSizeValue) textSizeValue.textContent = `${Math.round(textScale * 100)}%`
  }
  function onTextSize() {
    const value = Number(textSize.value)
    if (!Number.isFinite(value)) return
    textScale = Math.max(75, Math.min(250, value)) / 100
    try { localStorage.setItem('nadoc.dimensionTextSize', String(textScale * 100)) } catch { /* Optional preference. */ }
    updateTextSize(); _layoutDimensions(true, lastCamera)
  }
  updateTextSize()
  textSize?.addEventListener('input', onTextSize)

  function syncSelection() {
    const items = [live, ...records].filter(Boolean)
    if (!items.some(item => item.id === selectedId)) selectedId = null
    for (const item of items) item.visual.setSelected(item.id === selectedId)
    for (const row of list.querySelectorAll('.dimensions-row')) {
      const selected = row.dataset.dimensionId === selectedId
      row.classList.toggle('dimensions-row--selected', selected)
      row.querySelector('.dimensions-row__main')?.setAttribute('aria-pressed', String(selected))
    }
  }
  function selectDimension(id) {
    if (![live, ...records].some(item => item?.id === id)) return
    selectedId = id
    // Reveal the card without starting assembly gizmos or replacing a live item.
    rightSidebar?.open?.('properties', { replaceIfFull: true })
    collapsed = false
    body.style.display = ''
    heading.setAttribute('aria-expanded', 'true')
    arrow?.classList.remove('is-collapsed')
    setSectionCollapsed('right', 'dimensions-section', false)
    syncSelection()
    const row = [...list.querySelectorAll('.dimensions-row')].find(row => row.dataset.dimensionId === id)
    row?.scrollIntoView?.({ block: 'nearest' })
  }

  function _isAssembly() { return Boolean(store.getState().assemblyActive) }
  function _removeLive() {
    live?.visual?.dispose()
    live = null
  }

  function _clearPending() {
    pending = null
  }

  function _setLive(a, b, labels = ['Point A', 'Point B']) {
    if (!a || !b) { _removeLive(); _renderList(); return }
    if (!live) {
      live = {
        id: 'live', name: 'Current', a: a.clone(), b: b.clone(), labels,
        visible: true, visual: _makeVisual(scene, a, b, LIVE_COLOR),
      }
    } else {
      live.a.copy(a); live.b.copy(b); live.labels = labels
      live.visual.update(live.a, live.b)
    }
    _renderList()
  }

  function _removeRecord(id) {
    const index = records.findIndex(record => record.id === id)
    if (index < 0) return
    records[index].visual.dispose()
    records.splice(index, 1)
    saved.change([], [String(id)])
    _renderList()
  }

  function _toggleVisible(item) {
    item.visible = !item.visible
    item.visual.setVisible(item.visible)
    if (item.id !== 'live') saved.change([serialize(item)])
    _renderList()
  }

  function _row(item, isLive = false) {
    const row = document.createElement('div')
    row.className = `dimensions-row${isLive ? ' dimensions-row--live' : ''}`
    row.dataset.dimensionId = String(item.id)

    const main = document.createElement('button')
    main.type = 'button'
    main.className = 'dimensions-row__main'
    main.addEventListener('click', () => selectDimension(item.id))
    const name = document.createElement('div')
    name.className = 'dimensions-row__name'
    name.textContent = item.name
    name.title = `${item.labels[0]} → ${item.labels[1]}`
    const value = document.createElement('div')
    value.className = 'dimensions-row__value'
    value.textContent = `${dimensionDistance(item.a, item.b).toFixed(3)} nm`
    main.append(name, value)

    const eye = document.createElement('button')
    eye.type = 'button'
    eye.className = 'dimensions-row__button'
    eye.title = item.visible ? 'Hide dimension' : 'Show dimension'
    eye.setAttribute('aria-label', eye.title)
    eye.appendChild(icon(item.visible ? 'eye' : 'eye-off', { size: 14 }))
    eye.addEventListener('click', () => _toggleVisible(item))

    const remove = document.createElement('button')
    remove.type = 'button'
    remove.className = 'dimensions-row__button dimensions-row__button--delete'
    remove.title = isLive ? 'Clear current dimension' : 'Delete dimension'
    remove.setAttribute('aria-label', remove.title)
    remove.appendChild(icon('x', { size: 14 }))
    remove.addEventListener('click', () => {
      if (isLive) {
        _removeLive()
        if (!_isAssembly()) selectionManager.clearCtrlBeads?.()
        _renderList()
      } else _removeRecord(item.id)
    })
    row.addEventListener('click', event => { if (!event.target.closest('button')) selectDimension(item.id) })
    row.append(main, eye, remove)
    return row
  }

  function _layoutDimensions(force = false, renderCamera = camera) {
    if (disposed) return
    const rect = canvas.getBoundingClientRect()
    if (!rect.width || !rect.height) return
    lastCamera = renderCamera
    renderCamera.updateMatrixWorld()
    const signature = [...renderCamera.matrixWorld.elements, ...renderCamera.projectionMatrix.elements, rect.width, rect.height].join(',')
    if (force !== true && signature === layoutSignature) return
    layoutSignature = signature
    const project = point => {
      const p = point.clone().project(renderCamera)
      return { x: (p.x + 1) * rect.width / 2, y: (1 - p.y) * rect.height / 2 }
    }
    const items = [live, ...records].filter(item => item?.visible)
    const rows = dimensionLayout(items.map(item => ({ id: item.id, distance: dimensionDistance(item.a, item.b),
      a: project(item.a), b: project(item.b), worldA: item.a, worldB: item.b, visual: item.visual })), rect.width, rect.height, textScale)
    layoutRows = rows
    for (const row of rows) row.visual.layout(row, renderCamera, rect.width, rect.height)
  }

  function _renderList() {
    _layoutDimensions(true)
    list.replaceChildren()
    if (live) list.appendChild(_row(live, true))
    for (const record of [...records].sort((a, b) => dimensionDistance(b.a, b.b) - dimensionDistance(a.a, a.b))) list.appendChild(_row(record))
    syncSelection()
    if (!live && records.length === 0) {
      const empty = document.createElement('div')
      empty.className = 'dimensions-empty'
      empty.textContent = 'No dimensions recorded.'
      list.appendChild(empty)
    }
    if (recordButton) recordButton.disabled = !(live || pending)
    if (recordWrap) {
      const unavailable = !_isAssembly() && !pending
      recordWrap.title = unavailable ? 'You must first select exactly two bases.' : ''
      recordWrap.setAttribute('aria-label', unavailable ? recordWrap.title : 'Measure selected bases')
      if (recordButton) {
        recordButton.title = recordWrap.title
        // Disabled buttons do not consistently dispatch hover events. Let the
        // wrapper own the pointer so its native tooltip always appears.
        recordButton.style.pointerEvents = unavailable ? 'none' : ''
      }
    }
  }

  function _syncPartSelection() {
    if (collapsed || _isAssembly()) {
      _clearPending()
      return
    }
    const bases = selectionManager.getSelectedIndividualBases?.() ?? []
    if (bases.length !== 2) {
      _clearPending()
      return
    }
    pending = {
      a: bases[0].pos.clone(), b: bases[1].pos.clone(),
      labels: [_anchorLabel(bases[0], 'Base A'), _anchorLabel(bases[1], 'Base B')],
    }
  }

  function _disposeAssemblyHandles() {
    if (!assemblyHandles) return
    // TransformControls.detach()/dispose() may emit a final change event. Clear
    // the authoritative handle state first so that event cannot recreate a live
    // line after Clear or while the card is closing.
    const handles = assemblyHandles
    assemblyHandles = null
    for (const transform of handles.transforms) {
      transform.detach()
      transform.getHelper().parent?.remove(transform.getHelper())
      transform.dispose()
    }
    for (const dummy of handles.dummies) {
      dummy.traverse(child => {
        child.geometry?.dispose?.()
        _disposeMaterial(child.material)
      })
      dummy.parent?.remove(dummy)
    }
    controls.enabled = true
  }

  function _assemblySeedPoints() {
    const box = assemblyRenderer.getBoundingBox?.()
    if (box && !box.isEmpty()) {
      const center = box.getCenter(new THREE.Vector3())
      const size = box.getSize(new THREE.Vector3())
      const half = Math.max(size.x, size.y, size.z, 4) * 0.2
      return [center.clone().add(new THREE.Vector3(-half, 0, 0)), center.clone().add(new THREE.Vector3(half, 0, 0))]
    }
    const center = controls.target?.clone?.() ?? new THREE.Vector3()
    return [center.clone().add(new THREE.Vector3(-2, 0, 0)), center.clone().add(new THREE.Vector3(2, 0, 0))]
  }

  function _createAssemblyHandles() {
    if (assemblyHandles || collapsed || !_isAssembly()) return
    const points = _assemblySeedPoints()
    const dummies = points.map((point, index) => {
      const dummy = new THREE.Object3D()
      dummy.position.copy(point)
      dummy.userData.isDimensionGizmo = true
      const marker = new THREE.Mesh(
        new THREE.SphereGeometry(0.45, 16, 12),
        new THREE.MeshBasicMaterial({ color: index ? 0xffc857 : LIVE_COLOR, depthTest: false }),
      )
      marker.renderOrder = 1002
      dummy.add(marker)
      scene.add(dummy)
      return dummy
    })
    const transforms = dummies.map(dummy => {
      const transform = new TransformControls(camera, canvas)
      transform.setMode('translate')
      transform.setSpace('world')
      transform.setSize(0.72)
      transform.attach(dummy)
      scene.add(transform.getHelper())
      transform.addEventListener('dragging-changed', event => { controls.enabled = !event.value })
      transform.addEventListener('change', () => {
        if (assemblyHandles) _setLive(dummies[0].position, dummies[1].position)
      })
      return transform
    })
    assemblyHandles = { dummies, transforms }
    _setLive(dummies[0].position, dummies[1].position)
  }

  function _syncMode() {
    if (collapsed) {
      _disposeAssemblyHandles()
      _removeLive()
      _clearPending()
      _renderList()
      return
    }
    if (_isAssembly()) {
      _removeLive()
      _createAssemblyHandles()
      if (hint) hint.textContent = 'Drag either endpoint gizmo. Measure freezes the current dimension.'
    } else {
      _disposeAssemblyHandles()
      _removeLive()
      _syncPartSelection()
      if (hint) hint.textContent = 'Press D with two elements selected to measure nearest and farthest bases. Two individual bases give one dimension.'
    }
    _renderList()
  }

  function _applyCollapse() {
    body.style.display = collapsed ? 'none' : ''
    heading.setAttribute('aria-expanded', String(!collapsed))
    arrow?.classList.toggle('is-collapsed', collapsed)
    setSectionCollapsed('right', 'dimensions-section', collapsed)
    _syncMode()
  }

  function open() {
    rightSidebar?.open?.('properties', { replaceIfFull: true })
    collapsed = false
    _applyCollapse()
  }

  function close() {
    collapsed = true
    _applyCollapse()
  }

  function recordSelection() {
    const state = store.getState()
    const refs = state.selection?.items ?? []
    if (!state.assemblyActive && refs.length !== 2) return false
    const individual = !state.assemblyActive && refs.every(ref => ref.kind === 'base' || ref.kind === 'end')
    const groups = state.assemblyActive ? assemblyElementBases(state, assemblyRenderer)
      : selectionManager.getSelectedElementBases?.() ?? []
    if (!groups.length) return false
    const sources = dimensionExtremes(groups, { individual })
    if (!sources.length) {
      showToast('Select two elements containing DNA bases to measure.', { type: 'info' })
      return false
    }
    if (state.assemblyActive) { _disposeAssemblyHandles(); _removeLive() }
    saved.change(sources.map(source => serialize(_recordSource(source, false))).reverse())
    if (individual) selectionManager.clearSelectedIndividualBases?.()
    _clearPending()
    _renderList()
    return true
  }

  function _recordSource(source, persist = true) {
    const snapshot = {
      id: crypto.randomUUID(), name: source.name ?? `Dimension ${nextId++}`,
      a: source.a.clone(), b: source.b.clone(), labels: [...source.labels], visible: true,
    }
    snapshot.visual = _makeVisual(scene, snapshot.a, snapshot.b, RECORDED_COLOR)
    records.unshift(snapshot)
    if (persist) saved.change([serialize(snapshot)])
    return snapshot
  }

  function record() {
    const source = live ?? pending
    if (!source) return false
    _recordSource({ ...source, name: null })
    if (!_isAssembly()) {
      selectionManager.clearSelectedIndividualBases?.()
      _clearPending()
    }
    _renderList()
    return true
  }

  function clear({ persist = true } = {}) {
    if (persist) saved.change([], records.map(item => String(item.id)))
    _removeLive()
    _clearPending()
    for (const record of records) record.visual.dispose()
    records = []
    selectedId = null
    _renderList()
  }

  function _onHeadingKey(event) {
    if (event.key !== 'Enter' && event.key !== ' ') return
    event.preventDefault()
    collapsed ? open() : close()
  }
  heading.addEventListener('click', () => { collapsed ? open() : close() })
  heading.addEventListener('keydown', _onHeadingKey)
  recordButton?.addEventListener('click', record)
  clearButton?.addEventListener('click', clear)

  const removePicking = bindDimensionPicking(canvas, event => {
    _layoutDimensions(false, lastCamera)
    const rect = canvas.getBoundingClientRect()
    return pickDimension(layoutRows, {x: event.clientX - rect.left, y: event.clientY - rect.top})
  }, selectDimension)

  const removeBeforeRender = beforeSceneRender(scene, (_renderer, _scene, activeCamera) => _layoutDimensions(false, activeCamera))
  controls.addEventListener?.('change', _layoutDimensions)
  const resizeObserver = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => _layoutDimensions())
  resizeObserver?.observe(canvas)
  window.addEventListener('resize', _layoutDimensions)

  const unsubscribe = store.subscribe((next, prev) => {
    if (next.assemblyActive !== prev.assemblyActive) {
      _syncMode()
    } else if ((next.selection !== prev.selection ||
                next.currentGeometry !== prev.currentGeometry ||
                next.currentDesign !== prev.currentDesign) && !_isAssembly()) {
      _syncPartSelection()
      _renderList()
    }
  })
  const unsubscribeSidebar = rightSidebar?.onChange?.(({ activeTab, openPanels }) => {
    if (!(openPanels ? openPanels.includes('properties') : activeTab === 'properties') && !collapsed) close()
  })

  function serialize(item) {
    return { id: String(item.id), name: item.name, a: item.a.toArray(), b: item.b.toArray(), visible: item.visible }
  }
  function restore(items) {
    for (const item of records) item.visual.dispose()
    records = items.map(item => {
      const a = new THREE.Vector3().fromArray(item.a), b = new THREE.Vector3().fromArray(item.b)
      const visual = _makeVisual(scene, a, b, RECORDED_COLOR)
      visual.setVisible(item.visible)
      return { ...item, a, b, visual, labels: ['Point A', 'Point B'] }
    })
    nextId = Math.max(nextId, records.length + 1)
    _renderList()
  }
  const saved = initDimensionPersistence({ store, transport: persistence, onRecords: restore,
    onError: () => showToast('Dimensions could not be saved. Please retry before closing.', { type: 'error' }) })
  _applyCollapse()
  _renderList()

  return {
    open, close, record, recordSelection, clear,
    reset: () => { clear({ persist: false }); saved.reload() },
    isActive: () => !collapsed,
    getMeasurements: () => [live, ...records].filter(Boolean).map(item => ({
      id: item.id, name: item.name, distance: dimensionDistance(item.a, item.b), visible: item.visible,
    })),
    getAssemblyEndpoints: () => assemblyHandles?.dummies.map(dummy => dummy.position.toArray()) ?? [],
    setAssemblyEndpoint(index, position) {
      const dummy = assemblyHandles?.dummies[index]
      if (!dummy || !Array.isArray(position) || position.length !== 3) return false
      dummy.position.fromArray(position)
      dummy.updateMatrixWorld(true)
      _setLive(assemblyHandles.dummies[0].position, assemblyHandles.dummies[1].position)
      return true
    },
    dispose() {
      if (disposed) return
      disposed = true
      removePicking()
      textSize?.removeEventListener('input', onTextSize)
      removeBeforeRender()
      controls.removeEventListener?.('change', _layoutDimensions)
      resizeObserver?.disconnect()
      window.removeEventListener('resize', _layoutDimensions)
      saved.dispose()
      clear({ persist: false })
      _disposeAssemblyHandles()
      unsubscribe?.()
      unsubscribeSidebar?.()
      heading.removeEventListener('keydown', _onHeadingKey)
    },
  }
}
