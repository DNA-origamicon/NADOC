import { beforeEach, describe, expect, it, vi } from 'vitest'
import { JSDOM } from 'jsdom'
import * as THREE from 'three'
import { TransformControls } from 'three/addons/controls/TransformControls.js'
import { cloneMultiScene, initMultiView, MULTI_VIEW_REPRESENTATIONS, multiViewContentBounds, multiViewDesignCentroid, multiViewRects } from './multi_view.js'
vi.mock('./toast.js', () => ({ showToast: vi.fn() }))
import { showToast } from './toast.js'

describe('multi-view', () => {
  beforeEach(() => {
    const dom = new JSDOM('<div id="right-multi-view-body"></div><div id="area"><canvas id="canvas"></canvas></div>')
    globalThis.document = dom.window.document
    dom.window.HTMLElement.prototype.setPointerCapture = () => {}
    dom.window.HTMLElement.prototype.releasePointerCapture = () => {}
  })

  it('computes gap-free responsive layouts', () => {
    expect(multiViewRects(2, 901, 601)).toEqual([
      { x: 0, y: 0, w: 450, h: 601 }, { x: 450, y: 0, w: 451, h: 601 },
    ])
    expect(multiViewRects(3, 900, 600)).toHaveLength(3)
    expect(multiViewRects(4, 900, 600)).toHaveLength(4)
  })

  it('fits molecular geometry while excluding Hull-Audit-style helpers', () => {
    const root = new THREE.Group()
    const molecular = new THREE.Mesh(new THREE.BoxGeometry(2, 4, 6))
    molecular.position.set(10, 20, 30); root.add(molecular)
    const axes = new THREE.AxesHelper(1000); axes.position.set(-500, -500, -500); root.add(axes)
    const box = multiViewContentBounds(root)
    expect(box.getCenter(new THREE.Vector3()).toArray()).toEqual([10, 20, 30])
    expect(box.getSize(new THREE.Vector3()).toArray()).toEqual([2, 4, 6])
  })

  it('uses the arithmetic nucleotide centroid as the shared orbit target', () => {
    const fallback = new THREE.Vector3(99, 99, 99)
    const centroid = multiViewDesignCentroid({ currentGeometry: [
      { backbone_position: [0, 0, 0] },
      { axis_position: [3, 6, 9] },
      { base_position: [6, 0, 3] },
    ] }, fallback)
    expect(centroid.toArray()).toEqual([3, 2, 4])
    expect(multiViewDesignCentroid({ assemblyActive: true }, fallback).toArray()).toEqual([99, 99, 99])
  })

  it('preserves instance-only colors when cloning comparison scenes', () => {
    const scene = new THREE.Scene()
    const source = new THREE.InstancedMesh(
      new THREE.SphereGeometry(1), new THREE.MeshBasicMaterial({ color: 0xffffff }), 1)
    source.setColorAt(0, new THREE.Color(0xff3333))
    scene.add(source)
    const clone = cloneMultiScene(scene).children[0]
    const color = new THREE.Color()
    clone.getColorAt(0, color)
    expect(color.getHex()).toBe(0xff3333)
    expect(clone.material.vertexColors).toBe(false)
    expect(clone.geometry.getAttribute('color')).toBeUndefined()
  })

  it('copies hidden bounding boxes without retaining editor controls or live resources', () => {
    const scene = new THREE.Scene()
    const box = new THREE.Box3(new THREE.Vector3(-1, -2, -3), new THREE.Vector3(1, 2, 3))
    const helper = new THREE.Box3Helper(box)
    helper.visible = false
    const group = new THREE.Group()
    const controls = new TransformControls(new THREE.PerspectiveCamera())
    group.add(controls.getHelper(), helper)
    scene.add(group)
    const clone = cloneMultiScene(scene)
    expect(() => clone.updateMatrixWorld(true)).not.toThrow()
    expect(() => multiViewContentBounds(clone)).not.toThrow()
    expect(clone.children[0].children).toHaveLength(1)
    const copiedHelper = clone.children[0].children[0]
    expect(copiedHelper.box).toEqual(box)
    expect(copiedHelper.box).not.toBe(box)
    expect(copiedHelper.geometry).not.toBe(helper.geometry)
    expect(copiedHelper.material).not.toBe(helper.material)
    expect(group.children).toEqual([controls.getHelper(), helper])
  })

  it('does not duplicate helper-owned arrow children', () => {
    const scene = new THREE.Scene()
    const arrow = new THREE.ArrowHelper()
    scene.add(arrow)
    const clone = cloneMultiScene(scene).children[0]
    expect(clone.children).toEqual([clone.line, clone.cone])
    expect(clone.line.geometry).not.toBe(arrow.line.geometry)
    expect(clone.cone.material).not.toBe(arrow.cone.material)
  })

  it('creates configuration icons and per-panel representation/color selectors', async () => {
    const canvas = document.getElementById('canvas')
    Object.defineProperties(canvas, { clientWidth: { value: 900 }, clientHeight: { value: 600 } })
    const scene = new THREE.Scene()
    const renderer = { setScissorTest: vi.fn(), setViewport: vi.fn(), setScissor: vi.fn(), render: vi.fn(), getPixelRatio: () => 2 }
    scene.add(new THREE.Mesh(new THREE.BoxGeometry(4, 4, 4), new THREE.MeshBasicMaterial()))
    let renderFn
    const api = initMultiView({
      document, scene, camera: new THREE.PerspectiveCamera(55, 1, .1, 100), renderer, canvas,
      controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true },
      store: { getState: () => ({ assemblyActive: false }) },
      setRenderFn: fn => { renderFn = fn }, resetRenderFn: vi.fn(),
      setRepresentation: vi.fn(), setColoringMode: vi.fn(),
    })
    expect(document.querySelectorAll('.mv-layout-btn')).toHaveLength(3)
    await api.activate(3)
    expect(api.panels.map(panel => panel.representation)).toEqual([
      'hull-prism', 'cylinders', 'mrdna-fine', 'full',
    ])
    expect(api.panels.slice(0, 3).every(panel => panel.camera.fov === 55)).toBe(true)
    expect(document.querySelectorAll('.mv-viewport-panel')).toHaveLength(3)
    expect(document.querySelectorAll('.mv-viewport-grid .mv-representation')).toHaveLength(3)
    expect(document.querySelectorAll('.mv-viewport-grid .mv-coloring')).toHaveLength(3)
    document.querySelector('[data-panel="2"]').dispatchEvent(new document.defaultView.Event('pointerdown'))
    expect(api.getBroadcastView().scene).toBe(api.panels[1].renderScene)
    expect(api.getBroadcastView().pane).toBe(2)
    expect(MULTI_VIEW_REPRESENTATIONS).toContainEqual(['mrdna-coarse', 'mrDNA Coarse'])
    expect(MULTI_VIEW_REPRESENTATIONS).toContainEqual(['mrdna-fine', 'mrDNA Fine'])
    expect(MULTI_VIEW_REPRESENTATIONS).toContainEqual(['oxdna', 'oxDNA'])
    renderFn()
    expect(renderer.render).toHaveBeenCalledTimes(3)
    expect(renderer.setViewport.mock.calls).toEqual(multiViewRects(3, 900, 600).map(({ x, y, w, h }) => [x, y, w, h]))
    expect(renderer.setScissor.mock.calls).toEqual(renderer.setViewport.mock.calls)
    for (const panel of api.panels.slice(0, 3)) {
      panel.camera.updateMatrixWorld(true)
      for (const x of [-2, 2]) for (const y of [-2, 2]) for (const z of [-2, 2]) {
        const projected = new THREE.Vector3(x, y, z).project(panel.camera)
        expect(Math.abs(projected.x)).toBeLessThan(1)
        expect(Math.abs(projected.y)).toBeLessThan(1)
      }
    }
  })
})

it('releases the existing multi-view renderer for the transform history owner', async () => {
  document.body.innerHTML = '<div id="right-multi-view-body"></div><canvas id="canvas"></canvas>'
  const api = initMultiView({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: { setScissorTest: vi.fn(), setViewport: vi.fn() }, controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true },
    store: { getState: () => ({}) }, setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  try {
    await api.activate(2)
    const waits = []; window.dispatchEvent(new CustomEvent('nadoc:comparison-mode', { detail: { mode: 'transform-history', waits } }))
    await Promise.all(waits); expect(api.getCount()).toBe(1)
  } finally { api.dispose() }
})
it('does not change multi-view state when an existing owner refuses the mode transition', async () => {
  document.body.innerHTML = '<div id="right-multi-view-body"></div><canvas id="canvas"></canvas>'
  const api = initMultiView({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: { setScissorTest: vi.fn(), setViewport: vi.fn() }, controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true },
    store: { getState: () => ({}) }, setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  const block = event => event.detail.waits.push(Promise.reject(new Error('Publication unresolved')))
  window.addEventListener('nadoc:comparison-mode', block)
  try { await expect(api.activate(2)).rejects.toThrow('Publication unresolved'); expect(api.getCount()).toBe(1) }
  finally { window.removeEventListener('nadoc:comparison-mode', block); api.dispose() }
})
it('reports a refused layout button transition without an unhandled rejection', async () => {
  document.body.innerHTML = '<div id="right-multi-view-body"></div><canvas id="canvas"></canvas>'
  const api = initMultiView({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: { setScissorTest: vi.fn(), setViewport: vi.fn() }, controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true },
    store: { getState: () => ({}) }, setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn() })
  const block = event => event.detail.waits.push(Promise.reject(new Error('Resolve the saved result')))
  window.addEventListener('nadoc:comparison-mode', block)
  try {
    document.querySelector('.mv-layout-btn[data-count="2"]').click()
    await vi.waitFor(() => expect(showToast).toHaveBeenCalledWith('Resolve the saved result', { severity: 'error' }))
    expect(api.getCount()).toBe(1)
  } finally { window.removeEventListener('nadoc:comparison-mode', block); api.dispose() }
})

it('isolates pane history selections and exposes failures instead of a live fallback', async () => {
  document.body.innerHTML = '<div id="right-multi-view-body"></div><canvas id="canvas"></canvas>'
  const comparisonSource = { options: vi.fn(async () => ({ loadouts: [], features: [] })),
    build: vi.fn(async panel => { if (panel.position === 3) throw new Error('History unavailable'); return new THREE.Scene() }) }
  const api = initMultiView({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: { setScissorTest: vi.fn(), setViewport: vi.fn() }, controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true },
    store: { getState: () => ({}) }, setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn(), comparisonSource })
  try {
    await api.configure({ count: 2, sources: [{ position: -2 }, { position: 3 }] })
    expect(comparisonSource.build.mock.calls.map(([panel]) => panel.position)).toEqual([-2, 3])
    expect(document.querySelector('[data-panel="1"]').dataset.ready).toBe('true')
    expect(document.querySelector('[data-panel="2"]').dataset.ready).toBe('error')
    expect(document.querySelector('[data-panel="2"] .mv-panel-loading').textContent).toBe('History unavailable')
    document.querySelector('[data-panel="2"]').dispatchEvent(new Event('pointerdown'))
    expect(() => api.getBroadcastView()).toThrow('History unavailable')
  } finally { api.dispose() }
})

it('uses the viewport orbit mode, bindings, lens and live mode changes', async () => {
  document.body.innerHTML = '<div id="right-multi-view-body"></div><canvas id="canvas"></canvas>'
  let mode = 'multiscale', render
  const camera = new THREE.PerspectiveCamera(55); camera.position.set(0, 0, 20)
  const api = initMultiView({ document, scene: new THREE.Scene(), camera, canvas: document.getElementById('canvas'),
    renderer: { setScissorTest: vi.fn(), setViewport: vi.fn(), setScissor: vi.fn(), clear: vi.fn(), render: vi.fn() },
    controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true }, store: { getState: () => ({}) },
    getOrbitMode: () => mode, setRenderFn: fn => { render = fn }, resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn(),
  })
  await api.activate(2)
  expect(api.panels[0].controls.probeNavScale).toBeTypeOf('function')
  expect(api.panels[0].controls.mouseButtons).toMatchObject({ LEFT: null, MIDDLE: THREE.MOUSE.PAN, RIGHT: THREE.MOUSE.ROTATE })
  expect(api.panels[0].camera.fov).toBe(55)
  mode = 'orbit'; render()
  expect(api.panels[0].controls.constructor.name).toBe('OrbitControls')
  expect(api.getBroadcastView().pose.orbitMode).toBe('orbit')
  mode = 'trackball'; render()
  expect(api.panels[0].controls.constructor.name).toBe('TrackballControls')
  expect(api.panels[0].controls.noZoom).toBe(false)
  api.dispose()
})

it('toggles differences through canonical previews and removes highlights on exit', async () => {
  document.body.innerHTML = '<div id="right-multi-view-body"></div><canvas id="canvas"></canvas>'
  const comparisonSource = { options: vi.fn(async () => ({ loadouts: [], features: [] })), build: vi.fn(async panel => {
    const scene = new THREE.Scene()
    scene.comparisonGeometry = { points: new Map([['a', panel.position === 0 ? [1, 0, 0] : [0, 0, 0]]]), edges: new Map() }
    return scene
  }) }
  const api = initMultiView({ document, scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), canvas: document.getElementById('canvas'),
    renderer: { setScissorTest: vi.fn(), setViewport: vi.fn() }, controls: { target: new THREE.Vector3(), update: vi.fn(), enabled: true },
    store: { getState: () => ({}) }, comparisonSource, setRenderFn: vi.fn(), resetRenderFn: vi.fn(), setRepresentation: vi.fn(), setColoringMode: vi.fn(),
  })
  await api.configure({ count: 2, sources: [{ position: 0 }, {}] })
  const toggle = document.querySelector('.mv-highlight-differences')
  toggle.checked = true; toggle.dispatchEvent(new document.defaultView.Event('change'))
  await vi.waitFor(() => expect(document.querySelector('.mv-difference-status').textContent).toContain('1 moved'))
  expect(comparisonSource.build).toHaveBeenCalledWith(expect.objectContaining({ includeComparison: true }))
  const firstScene = api.panels[0].renderScene
  expect(firstScene.getObjectByName('multi-view-differences')).toBeDefined()
  toggle.checked = false; toggle.dispatchEvent(new document.defaultView.Event('change'))
  await vi.waitFor(() => expect(document.querySelector('.mv-difference-status').textContent).toBe(''))
  expect(firstScene.getObjectByName('multi-view-differences')).toBeUndefined()
  api.dispose()
})
