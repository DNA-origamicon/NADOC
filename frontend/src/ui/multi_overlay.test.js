import { beforeEach, describe, expect, it, vi } from 'vitest'
import { JSDOM } from 'jsdom'
import * as THREE from 'three'
import { designGeometryBounds, designLongestDimension, initMultiOverlay, overlayOffsets, overlayRenderOrder } from './multi_overlay.js'
vi.mock('./toast.js', () => ({ showToast: vi.fn() }))
import { showToast } from './toast.js'

describe('multi-overlay', () => {
  beforeEach(() => {
    const dom = new JSDOM('<div id="right-multi-overlay-body"></div><div><canvas id="canvas"></canvas></div>')
    globalThis.document = dom.window.document
  })

  it('spaces layers evenly across one longest-dimension interval per step', () => {
    expect(overlayOffsets(1, 1, 20)).toEqual([0])
    expect(overlayOffsets(2, 1, 20)).toEqual([-10, 10])
    expect(overlayOffsets(3, .5, 20)).toEqual([-10, 0, 10])
    expect(overlayOffsets(4, 0, 20)).toEqual([-0, -0, 0, 0])
  })

  it('measures separation from the design geometry rather than representation thickness', () => {
    expect(designLongestDimension({ currentGeometry: [
      { backbone_position: [-5, 2, 1] }, { axis_position: [15, 4, 8] },
    ] })).toBe(20)
  })

  it('uses stable current-design bounds independently of representation thickness', () => {
    const box = designGeometryBounds({ currentGeometry: [
      { axis_position: [-5, 1, 2] }, { backbone_position: [15, 4, 8] },
    ] })
    expect(box.getSize(new THREE.Vector3()).toArray()).toEqual([20, 3, 6])
    expect(designGeometryBounds({ assemblyActive: true, currentGeometry: [{ axis_position: [1, 2, 3] }] }).isEmpty()).toBe(true)
  })

  it('reverses transparent scene order when viewing separated layers from opposite sides', () => {
    const layers = [-2, 0, 2].map(x => {
      const renderScene = new THREE.Scene(); renderScene.position.x = x
      return { renderScene }
    })
    const camera = new THREE.PerspectiveCamera()
    camera.position.set(10, 0, 0); camera.lookAt(0, 0, 0)
    expect(overlayRenderOrder(layers, 3, camera)).toEqual([0, 1, 2])
    camera.position.set(-10, 0, 0); camera.lookAt(0, 0, 0)
    expect(overlayRenderOrder(layers, 3, camera)).toEqual([2, 1, 0])
  })

  it('creates 1-4 controls and numbered in-viewport layer rows', async () => {
    const canvas = document.getElementById('canvas')
    Object.defineProperties(canvas, { clientWidth: { value: 800 }, clientHeight: { value: 600 } })
    const scene = new THREE.Scene()
    scene.add(new THREE.Mesh(new THREE.BoxGeometry(2, 3, 4), new THREE.MeshBasicMaterial()))
    const camera = new THREE.PerspectiveCamera(55, 1, .1, 100)
    const renderer = { autoClear: true, setViewport: vi.fn(), setScissorTest: vi.fn(), render: vi.fn(), getPixelRatio: () => 2 }
    let renderFn
    const api = initMultiOverlay({
      document, scene, camera, renderer, canvas,
      controls: { target: new THREE.Vector3(), update: vi.fn() },
      store: { getState: () => ({ currentGeometry: [] }) },
      setRenderFn: fn => { renderFn = fn }, resetRenderFn: vi.fn(),
      setRepresentation: vi.fn(), setColoringMode: vi.fn(), getRepresentation: () => 'oxdna',
    })
    expect(document.querySelectorAll('.mo-count-btn')).toHaveLength(4)
    await api.activate(4)
    expect(api.layers.map(layer => layer.representation)).toEqual([
      'oxdna', 'cylinders', 'cylinders', 'cylinders',
    ])
    await vi.waitFor(() => expect(document.querySelectorAll('.mo-layer-row[data-ready="true"]')).toHaveLength(4))
    expect(document.querySelectorAll('.mo-representation')).toHaveLength(4)
    expect([...document.querySelector('.mo-representation').options].map(option => option.value))
      .toEqual(expect.arrayContaining(['mrdna-coarse', 'mrdna-fine', 'oxdna']))
    expect(document.querySelectorAll('.mo-coloring')).toHaveLength(4)
    expect(document.querySelectorAll('.mo-opacity')).toHaveLength(4)
    const opacity = document.querySelectorAll('.mo-opacity')[1]
    opacity.value = '0.35'; opacity.dispatchEvent(new Event('input', { bubbles: true }))
    let layerMaterial
    api.layers[1].renderScene.traverse(obj => { if (obj.material) layerMaterial = obj.material })
    expect(layerMaterial.opacity).toBeCloseTo(0.35)
    const separation = document.querySelector('.mo-separation-row input')
    separation.value = '1'; separation.dispatchEvent(new Event('input', { bubbles: true }))
    expect(api.layers.map(layer => layer.renderScene.position.x)).toEqual([-6, -2, 2, 6])
    const shared = api.getBroadcastView()
    expect(shared.scene.children).toEqual(api.layers.map(layer => layer.renderScene))
    expect(shared.view.overlay).toEqual(shared.scene.children.map(layer => layer.uuid))
    expect(api.getBroadcastView().scene).toBe(shared.scene)
    expect(shared.scene.children.every(layer => layer.parent === null)).toBe(true)
    renderFn()
    expect(renderer.setViewport).toHaveBeenCalledWith(0, 0, 800, 600)
    expect(renderer.render).toHaveBeenCalledTimes(4)
  })

  it('refreshes edited design layers without resetting the presenter camera', async () => {
    const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(55, 1, .1, 100)
    const controls = { target: new THREE.Vector3(), update: vi.fn() }
    let subscriber, state = { currentDesign: { id: 'part' }, currentGeometry: [] }
    const api = initMultiOverlay({ document, scene, camera, canvas: document.getElementById('canvas'),
      renderer: {}, controls, setRenderFn: vi.fn(), resetRenderFn: vi.fn(),
      store: { getState: () => state, subscribe: fn => { subscriber = fn; return vi.fn() } },
      setRepresentation: vi.fn(), setColoringMode: vi.fn(),
    })
    scene.add(new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial()))
    await api.activate(2)
    const first = api.getBroadcastView().view.overlay
    camera.position.set(33, 44, 55); controls.target.set(1, 2, 3)
    scene.add(new THREE.Mesh(new THREE.SphereGeometry(), new THREE.MeshBasicMaterial()))
    const previous = state; state = { ...state, currentDesign: { id: 'part', overhangs: ['new'] } }
    subscriber(state, previous)
    expect(() => api.getBroadcastView()).toThrow('Waiting')
    await vi.waitFor(() => expect(api.getBroadcastView().view.overlay).not.toEqual(first))
    expect(api.layers.slice(0, 2).every(layer => layer.renderScene.children.filter(o => o.isMesh).length === 2)).toBe(true)
    expect(camera.position.toArray()).toEqual([33, 44, 55])
    expect(controls.target.toArray()).toEqual([1, 2, 3])
    api.dispose()
  })
})

it('releases the existing overlay renderer for the transform history owner', async () => {
  document.body.innerHTML = '<div id="right-multi-overlay-body"></div><canvas id="canvas"></canvas>'
  const api = initMultiOverlay({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: {}, controls: { target: new THREE.Vector3(), update: vi.fn() }, store: { getState: () => ({}) },
    setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  try {
    await api.activate(2)
    const waits = []; window.dispatchEvent(new CustomEvent('nadoc:comparison-mode', { detail: { mode: 'transform-history', waits } }))
    await Promise.all(waits); expect(api.getCount()).toBe(0)
  } finally { api.dispose() }
})
it('does not change overlay state when an existing owner refuses the mode transition', async () => {
  document.body.innerHTML = '<div id="right-multi-overlay-body"></div><canvas id="canvas"></canvas>'
  const api = initMultiOverlay({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: {}, controls: { target: new THREE.Vector3(), update: vi.fn() }, store: { getState: () => ({}) },
    setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  const block = event => event.detail.waits.push(Promise.reject(new Error('Publication unresolved')))
  window.addEventListener('nadoc:comparison-mode', block)
  try { await expect(api.activate(2)).rejects.toThrow('Publication unresolved'); expect(api.getCount()).toBe(0) }
  finally { window.removeEventListener('nadoc:comparison-mode', block); api.dispose() }
})
it('reports a refused overlay button transition without an unhandled rejection', async () => {
  document.body.innerHTML = '<div id="right-multi-overlay-body"></div><canvas id="canvas"></canvas>'
  const api = initMultiOverlay({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: {}, controls: { target: new THREE.Vector3(), update: vi.fn() }, store: { getState: () => ({}) },
    setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  const block = event => event.detail.waits.push(Promise.reject(new Error('Resolve the saved result')))
  window.addEventListener('nadoc:comparison-mode', block)
  try {
    document.querySelector('.mo-count-btn[data-count="2"]').click()
    await vi.waitFor(() => expect(showToast).toHaveBeenCalledWith('Resolve the saved result', { severity: 'error' }))
    expect(api.getCount()).toBe(0)
  } finally { window.removeEventListener('nadoc:comparison-mode', block); api.dispose() }
})

it('refreshes every simulation layer, preserves the camera, and ignores identical reapplies', async () => {
  document.body.innerHTML = '<div id="right-multi-overlay-body"></div><canvas id="canvas"></canvas>'
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera()
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial())
  scene.add(mesh)
  let updates = null, notify
  const representation = vi.fn(async () => { mesh.position.x = updates?.[0].backbone_position[0] ?? 0; notify?.() })
  const controls = { target: new THREE.Vector3(), update: vi.fn() }
  const api = initMultiOverlay({ document, scene, camera, canvas: document.getElementById('canvas'), renderer: {}, controls,
    store: { getState: () => ({}) }, setRenderFn: vi.fn(), resetRenderFn: vi.fn(),
    setRepresentation: representation, setColoringMode: vi.fn(),
    simulationDisplay: { active: () => !!updates },
    designRenderer: { getFemPositions: () => updates, subscribeSimulation: fn => { notify = fn; return () => { notify = null } } },
  })
  try {
    await api.configure({ count: 4, representations: ['beads', 'surface', 'oxdna', 'cylinders'] })
    await vi.waitFor(() => expect(() => api.getBroadcastView()).not.toThrow())
    camera.position.set(21,22,23)
    updates = [{ backbone_position: [12,0,0] }]; notify()
    await vi.waitFor(() => {
      expect(() => api.getBroadcastView()).not.toThrow()
      expect(api.layers.map(l => l.renderScene.children[0].position.x)).toEqual([12,12,12,12])
    })
    expect(api.layers[3].effectiveRepresentation).toBe('full')
    expect(camera.position.toArray()).toEqual([21,22,23])
    const calls = representation.mock.calls.length
    notify(); await new Promise(resolve => setTimeout(resolve, 80))
    expect(representation).toHaveBeenCalledTimes(calls)
    updates = [{ backbone_position: [-7,0,0] }]; notify()
    await vi.waitFor(() => expect(api.layers.every(l => l.renderScene.children[0].position.x === -7)).toBe(true))
    updates = null; notify()
    await vi.waitFor(() => expect(api.layers.every(l => l.renderScene.children[0].position.x === 0)).toBe(true))
    expect(api.layers[3].effectiveRepresentation).toBe('cylinders')
  } finally { api.dispose() }
})

it('compares selected states with cached filtering and draws full-opacity highlights last', async () => {
  document.body.innerHTML = '<div id="right-multi-overlay-body"></div><canvas id="canvas"></canvas>'
  const source = {
    options: vi.fn(async () => ({ loadouts: [{ id: 'other', name: 'Other' }], features: [{ position: 0, label: 'Sweep' }] })),
    build: vi.fn(async layer => {
      const scene = new THREE.Scene()
      scene.add(new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial()))
      if (layer.includeComparison) scene.comparisonGeometry = {
        points: new Map([['part/n/a/axis', [layer.loadoutId ? 3 : 0, 0, 0]], ['part/n/b/axis', [layer.loadoutId ? .1 : 0, 1, 0]]]), edges: new Map(),
      }
      return scene
    }),
  }
  let renderFn
  const draws = []
  const renderer = { autoClear: true, setViewport: vi.fn(), setScissorTest: vi.fn(), clearDepth: vi.fn(),
    render: scene => draws.push(scene.children.filter(child => child.visible).map(child => child.name)),
  }
  const api = initMultiOverlay({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer, controls: { target: new THREE.Vector3(), update: vi.fn() }, store: { getState: () => ({}) }, comparisonSource: source,
    setRenderFn: fn => { renderFn = fn }, resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  try {
    await api.configure({ count: 2, sources: [{}, { loadoutId: 'other' }] })
    await vi.waitFor(() => expect(document.querySelectorAll('.mv-loadout')[1].value).toBe('other'))
    expect(document.querySelector('.mv-history').title).toBe('Layer 1 feature log position')
    const toggle = document.querySelector('.mo-highlight-differences')
    const initialCalls = source.build.mock.calls.length
    toggle.click()
    await vi.waitFor(() => expect(document.querySelector('.mv-difference-status').textContent).toContain('2 moved'))
    expect(source.build).toHaveBeenCalledTimes(initialCalls + 2)
    expect(document.querySelector('.mv-difference-status').textContent).toContain('Layer 1 is the reference')
    const slider = document.querySelector('.mv-difference-limit'), calls = source.build.mock.calls.length
    for (const value of ['.2', '2', '1']) { slider.value = value; slider.dispatchEvent(new Event('input')) }
    expect(document.querySelector('.mv-difference-spinner').hidden).toBe(false)
    expect(() => api.getBroadcastView()).toThrow('Waiting')
    await vi.waitFor(() => expect(document.querySelector('.mv-difference-status').textContent).toContain('1 moved'))
    expect(source.build).toHaveBeenCalledTimes(calls)
    const opacity = document.querySelectorAll('.mo-opacity')[1]
    opacity.value = '0'; opacity.dispatchEvent(new Event('input'))
    const group = api.layers[1].renderScene.getObjectByName('multi-view-differences')
    expect(group.children[0].material.opacity).toBe(1)
    expect(group.children[0].material.depthWrite).toBe(false)
    renderFn()
    expect(draws.slice(0, 2).flat()).not.toContain('multi-view-differences')
    expect(draws.slice(2)).toEqual([['multi-view-differences'], ['multi-view-differences']])
    toggle.click()
    expect(document.querySelector('.mv-difference-limit')).toBeNull()
    expect(api.layers[1].renderScene.getObjectByName('multi-view-differences')).toBeUndefined()
    toggle.click()
    await vi.waitFor(() => expect(document.querySelector('.mv-difference-status').textContent).toContain('1 moved'))
    expect(source.build).toHaveBeenCalledTimes(calls)
    await api.activate(0)
    expect(document.querySelector('.mv-difference-spinner').hidden).toBe(true)
  } finally { api.dispose() }
})
