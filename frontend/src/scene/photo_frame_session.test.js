import { registerEMExport } from './em_export.js'
import { registerZoomVolumes } from './zoom_volume_export.js'
/**
 * beginFrameSession — the offscreen render session behind the tiled PNG export
 * and the photo-mode video export.
 *
 * Lives in its own file because it needs `three`'s WebGLRenderer and the
 * postprocessing passes MODULE-MOCKED (vitest module mocks are file-scoped, and
 * photo_mode.test.js's 100-odd cases want the real ones).
 *
 * The load-bearing assertion is `renders N frames from ONE offscreen renderer`.
 * That is the entire reason this function exists rather than a loop over
 * renderToBlob: browsers block new WebGL contexts after ~30, so a per-frame
 * context dies partway through any real animation.
 */

import { describe, it, expect, beforeEach, vi } from 'vitest'
import * as THREE from 'three'
import { registerSilhouetteHighlights } from './silhouette_highlight.js'

// ── Module mocks ─────────────────────────────────────────────────────────────
// Only WebGLRenderer is replaced; everything else in three stays real, because
// the mode leans on Vector3/Quaternion/Box3/Scene maths throughout.

const rendererCtor = vi.fn()
const rendererInstances = []
const { drawAnnotations, syncAnnotations } = vi.hoisted(() => ({ drawAnnotations: vi.fn(), syncAnnotations: vi.fn() }))
vi.mock('./annotation_overlay.js', () => ({ drawSceneAnnotations: drawAnnotations, syncSceneAnnotations: syncAnnotations }))

vi.mock('three', async (importOriginal) => {
  const actual = await importOriginal()
  class FakeWebGLRenderer {
    constructor(opts) {
      rendererCtor(opts)
      rendererInstances.push(this)
      this.submittedRanges = []
      this.capabilities = { maxTextureSize: 4096, isWebGL2: true }
      this.shadowMap = { enabled: false, type: null, autoUpdate: true }
      this.toneMapping = actual.NoToneMapping
      this.toneMappingExposure = 1
      this.disposed = false
    }
    setPixelRatio() {}
    setSize() {}
    setClearColor() {}
    getContext() { return null }
    render() {}
    renderBufferDirect(camera, scene, geometry) {
      if (geometry.drawRange.count > 30_000_000) throw Error('Browser draw limit exceeded')
      this.submittedRanges.push({ ...geometry.drawRange })
    }
    resetState() {}
    dispose() { this.disposed = true }
  }
  return { ...actual, WebGLRenderer: FakeWebGLRenderer }
})

const composerDispose = vi.fn()
vi.mock('three/addons/postprocessing/EffectComposer.js', () => ({
  EffectComposer: class {
    constructor() { this.passes = [] }
    addPass(p) { this.passes.push(p) }
    setSize() {}
    render() { this.rendered = (this.rendered ?? 0) + 1 }
    dispose() { composerDispose() }
  },
}))
vi.mock('three/addons/postprocessing/RenderPass.js', () => ({ RenderPass: class {} }))
vi.mock('three/addons/postprocessing/SMAAPass.js',   () => ({ SMAAPass: class {} }))
vi.mock('three/addons/postprocessing/OutputPass.js', () => ({ OutputPass: class {} }))

const { createPhotoMode } = await import('./photo_mode.js')

// ── Harness ──────────────────────────────────────────────────────────────────

function makeSceneCtx() {
  const scene  = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 2000)
  camera.position.set(0, 0, 50)
  const renderer = {
    toneMapping: THREE.NoToneMapping,
    toneMappingExposure: 1,
    shadowMap: { enabled: false, type: null },
    getClearColor: (t) => t.set(0x123456),
    getClearAlpha: () => 1,
    setClearColor: vi.fn(),
    getDrawingBufferSize: (t) => t.set(800, 600),
    getRenderTarget: () => null,
    setRenderTarget: vi.fn(),
    getContext: () => null,
    render: vi.fn(),
    clear: vi.fn(),
    getSize: (t) => t.set(800, 600),
    getPixelRatio: () => 1,
    capabilities: { isWebGL2: true },
  }
  const ctx = {
    scene, camera, renderer,
    renderFn: null, resizeFn: null,
    setRenderFn(fn) { ctx.renderFn = fn },
    resetRenderFn() { ctx.renderFn = null },
    setResizeCallback(fn) { ctx.resizeFn = fn },
    clearResizeCallback() { ctx.resizeFn = null },
  }
  return ctx
}

/** jsdom canvases have no 2D context and no toBlob — stub just enough. */
function stubCanvas2D() {
  HTMLCanvasElement.prototype.getContext = function () {
    return { drawImage: vi.fn(), clearRect: vi.fn() }
  }
  HTMLCanvasElement.prototype.toBlob = function (cb) { cb(new Blob(['x'], { type: 'image/png' })) }
}

describe('beginFrameSession', () => {
  let ctx, mode

  beforeEach(() => {
    rendererCtor.mockClear()
    composerDispose.mockClear()
    stubCanvas2D()
    ctx = makeSceneCtx()
    ctx.scene.add(new THREE.Mesh(new THREE.BoxGeometry(2, 2, 2), new THREE.MeshPhongMaterial()))
    mode = createPhotoMode(ctx)
  })

  it('refuses when the mode is not active', () => {
    expect(() => mode.beginFrameSession(100, 100)).toThrow(/active/)
  })

  it('renders N frames from ONE offscreen renderer', async () => {
    mode.activate()
    rendererCtor.mockClear()                 // ignore anything activate() built

    const session = mode.beginFrameSession(640, 480)
    // One probe renderer + one offscreen renderer, and that is the whole budget.
    const afterOpen = rendererCtor.mock.calls.length
    expect(afterOpen).toBe(2)

    for (let i = 0; i < 40; i++) await session.renderFrame()

    // 40 frames — well past the ~30-context browser limit that killed the
    // renderToBlob-per-frame approach. Still 2.
    expect(rendererCtor.mock.calls.length).toBe(afterOpen)
    session.dispose()
  })

  it('exports detailed surface meshes without exceeding the browser draw limit', () => {
    mode.activate()
    const session = mode.beginFrameSession(640, 480)
    const exportRenderer = rendererInstances.at(-1)
    const geometry = new THREE.BufferGeometry()
    // A metadata-only mesh exercises the export renderer without a giant allocation.
    geometry.index = { count: 42_018_990 }
    exportRenderer.renderBufferDirect(ctx.camera, ctx.scene, geometry, {}, { isMesh: true })
    expect(exportRenderer.submittedRanges.reduce((n, r) => n + r.count, 0)).toBe(42_018_990)
    expect(exportRenderer.submittedRanges.every(r => r.count <= 30_000_000)).toBe(true)
    expect(geometry.drawRange).toEqual({ start: 0, count: Infinity })
    session.dispose()
  })

  it('bakes a context-local studio environment for preview and export', async () => {
    const baked = []
    ctx.bakeStudioEnvironment = vi.fn(() => {
      const texture = { dispose: vi.fn() }
      baked.push(texture)
      return texture
    })
    mode = createPhotoMode(ctx)
    mode.activate()
    expect(ctx.scene.environment).toBe(baked[0])

    const session = mode.beginFrameSession(320, 240)
    expect(ctx.bakeStudioEnvironment).toHaveBeenCalledTimes(2)
    expect(baked[1]).not.toBe(baked[0])
    await session.renderFrame()
    // The export PMREM is bound only for its synchronous draw; the live scene
    // gets its preview-context texture back before toBlob yields.
    expect(ctx.scene.environment).toBe(baked[0])

    session.dispose()
    expect(baked[1].dispose).toHaveBeenCalledTimes(1)
    expect(baked[0].dispose).not.toHaveBeenCalled()
    mode.deactivate()
    expect(baked[0].dispose).toHaveBeenCalledTimes(1)
  })

  it('the per-frame renderToBlob loop this replaced would blow the context budget', async () => {
    // The discriminator for the test above: same 40 frames, the OLD way. Each
    // renderToBlob is its own probe + offscreen context, so this is 80 — and a
    // browser stops handing them out around 30 ("Web page caused context loss
    // and was blocked"), which is why beginFrameSession exists at all.
    mode.activate()
    rendererCtor.mockClear()
    for (let i = 0; i < 40; i++) await mode.renderToBlob(320, 240)
    expect(rendererCtor.mock.calls.length).toBe(80)
    expect(rendererCtor.mock.calls.length).toBeGreaterThan(30)
  })

  it('renderFrame() returns a PNG blob and restores the camera each frame', async () => {
    mode.activate()
    const session = mode.beginFrameSession(640, 480)
    const aspect = ctx.camera.aspect
    const blob = await session.renderFrame()

    expect(blob).toBeInstanceOf(Blob)
    expect(blob.type).toBe('image/png')
    expect(ctx.camera.aspect).toBe(aspect)               // restored in the finally
    expect(ctx.camera.view?.enabled).toBeFalsy()          // clearViewOffset()
    session.dispose()
  })

  it('scales highlight width using the full export and live drawing buffer, including tiled high-DPI exports', () => {
    ctx.renderer.getDrawingBufferSize = t => t.set(1600, 1200)
    ctx.renderer.getPixelRatio = () => 2
    mode.activate()
    const renderHighlight = vi.fn()
    const unregister = registerSilhouetteHighlights(ctx.scene, renderHighlight)
    const session = mode.beginFrameSession(6000, 4800)
    try {
      session.renderFrameToCanvas()
      expect(renderHighlight).toHaveBeenCalledTimes(4)
      for (const [, camera, scale] of renderHighlight.mock.calls) {
        expect(camera).toBe(ctx.camera)
        expect(scale).toBe(4)
      }
    } finally { session.dispose(); unregister() }
  })

  it('composites annotations once per complete frame with the export projection, then restores the preview', () => {
    mode.activate()
    const savedAspect = ctx.camera.aspect
    drawAnnotations.mockClear()
    syncAnnotations.mockClear()
    drawAnnotations.mockImplementation((scene, context, width, height, camera) => {
      expect(scene).toBe(ctx.scene)
      expect(width).toBe(4200)
      expect(height).toBe(2970)
      expect(camera.aspect).toBeCloseTo(width / height)
      expect(camera.view?.enabled).toBe(false)
      expect(context.drawImage).toHaveBeenCalledTimes(2)
    })
    const session = mode.beginFrameSession(4200, 2970)
    session.renderFrameToCanvas()
    expect(drawAnnotations).toHaveBeenCalledOnce()
    expect(syncAnnotations).toHaveBeenCalledTimes(2)
    expect(ctx.camera.aspect).toBe(savedAspect)
    session.dispose()
    drawAnnotations.mockReset()
  })

  it('draws saved zoom insets once after tiled photo rendering with the export camera', async () => {
    mode.activate()
    const draw = vi.fn((sceneContext, width, height, camera) => {
      expect(width).toBe(4200); expect(height).toBe(2970)
      expect(camera).toBe(ctx.camera); expect(camera.aspect).toBeCloseTo(4200 / 2970)
      expect(camera.view?.enabled).toBe(false)
    })
    const unregister = registerZoomVolumes(ctx.scene, { settle: async () => true, draw })
    const session = mode.beginFrameSession(4200, 2970)
    try { await session.settleOverlays(); session.renderFrameToCanvas(); expect(draw).toHaveBeenCalledOnce() }
    finally { session.dispose(); unregister() }
  })

  it('blocks PNG and video session capture until EM has settled and preserves EM lights', async () => {
    const light = new THREE.PointLight(); light.userData.emLight = true; ctx.scene.add(light)
    mode.activate(); expect(light.visible).toBe(true); expect(light.castShadow).toBe(false)
    let release, done=false
    const unregister=registerEMExport(ctx.scene,()=>new Promise(r=>{release=r}))
    const capture=mode.renderToBlob(320,240).then(()=>{done=true})
    await Promise.resolve(); expect(done).toBe(false)
    release(); await capture; expect(done).toBe(true)
    const session=mode.beginFrameSession(320,240)
    const settled=session.settleOverlays(); release(); await settled
    unregister(); session.dispose(); mode.deactivate(); expect(light.visible).toBe(true)
  })

  it('tiles anything above the GPU max texture size', () => {
    mode.activate()
    // maxTextureSize is 4096 in the fake; 300 DPI is 4200×2970.
    expect(mode.beginFrameSession(4200, 2970).tiles).toBe(2)
    expect(mode.beginFrameSession(1920, 1080).tiles).toBe(1)
  })

  it('renderFrame() after dispose() throws, and dispose() is idempotent', async () => {
    mode.activate()
    const session = mode.beginFrameSession(320, 240)
    session.dispose()
    session.dispose()                                // must not throw
    expect(composerDispose).toHaveBeenCalledTimes(1)
    await expect(session.renderFrame()).rejects.toThrow(/dispose/)
  })

  it('resyncs when the mesh set changes between frames', async () => {
    mode.activate()
    const session = mode.beginFrameSession(320, 240)
    const existing = ctx.scene.children.find(c => c.isMesh)

    // sceneSignature keys on object/geometry ids and instance counts, NOT
    // materials — so vandalising a material alone must NOT trigger a re-swap.
    existing.material = new THREE.MeshPhongMaterial()
    await session.renderFrame()
    expect(existing.material.isMeshPhysicalMaterial).toBeFalsy()

    // A trajectory keyframe swapping the heavy rep in looks exactly like this:
    // a brand-new mesh carrying the EDITOR's material. THAT the signature sees.
    const fresh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshPhongMaterial())
    ctx.scene.add(fresh)
    await session.renderFrame()

    expect(fresh.material.isMeshPhysicalMaterial).toBe(true)     // photo look applied
    expect(existing.material.isMeshPhysicalMaterial).toBe(true)  // and the old one repaired
    session.dispose()
  })

  it('followMotion refits the shadow frustum every frame; without it, never', async () => {
    mode.activate()
    const moving = ctx.scene.children.find(c => c.isMesh)
    const centerX = () => mode.getDiagnostics().bounds.center[0]

    // Same mesh set, MOVED geometry — the signature cannot see this, which is
    // exactly what a cluster rotation does mid-animation.
    const still = mode.beginFrameSession(320, 240)
    await still.renderFrame()
    const x0 = centerX()
    moving.position.set(500, 0, 0)
    await still.renderFrame()
    expect(centerX()).toBeCloseTo(x0, 6)                        // stale, by design
    still.dispose()

    moving.position.set(0, 0, 0)
    mode.resync()
    const follow = mode.beginFrameSession(320, 240, { followMotion: true })
    moving.position.set(500, 0, 0)
    await follow.renderFrame()
    expect(centerX()).toBeGreaterThan(400)                       // refitted
    follow.dispose()
  })

  it('followMotion refits WITHOUT rebuilding the light rig', async () => {
    // _rebuildRig calls applyLighting, which clears the group and constructs
    // fresh lights — discarding the key light's 2048² shadow MAP. Once on a
    // settings change is fine; at 30 fps it is a texture realloc per frame.
    // So the followMotion path must refit bounds and keep the same light objects.
    mode.activate()
    const before = mode._getKeyLight()
    const moving = ctx.scene.children.find(c => c.isMesh)

    const session = mode.beginFrameSession(320, 240, { followMotion: true })
    for (let i = 1; i <= 5; i++) {
      moving.position.set(i * 100, 0, 0)
      await session.renderFrame()
    }

    expect(mode._getKeyLight()).toBe(before)              // same object, same shadow map
    expect(mode.getDiagnostics().bounds.center[0]).toBeGreaterThan(400)  // but refitted
    session.dispose()
  })

  it('renderToBlob is a one-shot session and still refuses when inactive', async () => {
    await expect(mode.renderToBlob(100, 100)).rejects.toThrow(/active/)
    mode.activate()
    rendererCtor.mockClear()
    const blob = await mode.renderToBlob(320, 240)
    expect(blob).toBeInstanceOf(Blob)
    expect(rendererCtor.mock.calls.length).toBe(2)   // probe + offscreen, then disposed
    expect(composerDispose).toHaveBeenCalledTimes(1)
  })
})
