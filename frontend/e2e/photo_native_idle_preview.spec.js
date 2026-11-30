import { test, expect } from '@playwright/test'
import { guardNativeLease } from './native_lease_guard.js'

// Graphics only: no documents, jobs or downloads. afterEach releases the exact
// native lease on failure; API teardown owns nadoc-optix-* scratch cleanup.
guardNativeLease(test)
test('native Appearance refines an idle oblique multiscale view on entry and after motion', async ({ page }) => {
  test.skip(!process.env.NADOC_TEST_OPTIX, 'Explicit native GPU check')
  test.setTimeout(180000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/native-idle-preview-check', route => route.fulfill({ contentType: 'text/html', body: '<html><body></body></html>' }))
  await page.goto('/native-idle-preview-check')
  await page.evaluate(async () => {
    const T = await import('/node_modules/three/build/three.module.js')
    const { createPhotoMode } = await import('/src/scene/photo_mode.js')
    const { initPhotoPanel } = await import('/src/ui/photo_panel.js')
    const { makeMultiscaleControls } = await import('/src/scene/multiscale_controls.js')
    await import('/src/styles/components.css')
    const html = new DOMParser().parseFromString(await (await fetch('/')).text(), 'text/html')
    const panel = html.getElementById('photo-settings'); panel.disabled = false; document.body.append(panel)
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(45, 1.5, .1, 100)
    camera.position.set(-17.53329604780619, 15.150513425916278, 3.3223355484898054)
    camera.up.set(.042066950499517426, .9958614522516052, .08056264391760905)
    const target = new T.Vector3(-3.1369699771874773, 13.659682618594967, 14.233737581816875)
    const geometry = new T.SphereGeometry(1, 16, 12), material = new T.MeshPhysicalMaterial({ color: 0xdd6655, roughness: .3 })
    const mesh = new T.Mesh(geometry, material); mesh.position.copy(target)
    scene.add(mesh, new T.AmbientLight(0xffffff, .5))
    const renderer = new T.WebGLRenderer(); renderer.setPixelRatio(1); renderer.setSize(96, 64)
    document.body.append(renderer.domElement)
    const controls = makeMultiscaleControls(camera, renderer.domElement, target, () => new Float64Array())
    let draw = () => renderer.render(scene, camera)
    const mode = createPhotoMode({ scene, camera, renderer, setRenderFn: fn => draw = fn, resetRenderFn: () => draw = () => renderer.render(scene, camera), setResizeCallback() {}, clearResizeCallback() {} })
    const ui = initPhotoPanel(mode); mode.activate(); ui.onEnter(); mode.setPathTraceSamples(1)
    mode.setFOV(35)
    camera.position.set(-17.53329604780619, 15.150513425916278, 3.3223355484898054)
    camera.up.set(.042066950499517426, .9958614522516052, .08056264391760905)
    controls.target.copy(target)
    const state = window.__idleNative = { mode, ui, geometry, material, renderer, camera, controls, requests: [], stats: [] }
    const original = window.fetch
    window.fetch = async (...args) => {
      const frame = String(args[0]).endsWith('/frame')
      if (frame) {
        const headers = new Headers(args[1].headers)
        state.requests.push(['width', 'height', 'samples'].map(key => Number(headers.get(`x-nadoc-frame-${key}`))))
      }
      const response = await original(...args)
      if (frame && response.ok) state.stats.push(JSON.parse(response.headers.get('X-NADOC-Render-Stats')))
      return response
    }
    const animate = () => { controls.update(); draw(); state.raf = requestAnimationFrame(animate) }; animate()
  })
  try {
    await page.locator('#photo-advanced > summary').click()
    await page.locator('#photo-trace-preview-backend').selectOption('optix')
    await page.locator('#photo-path-tracing').check()
    await page.waitForFunction(() => {
      const status = window.__idleNative.mode.getPathTracingStatus()
      return status.samples === 1 || status.error
    }, null, { timeout: 120000 })
    const result = await page.evaluate(() => ({ status: window.__idleNative.mode.getPathTracingStatus(), requests: window.__idleNative.requests, stats: window.__idleNative.stats }))
    expect(result.status).toMatchObject({ backend: 'optix', samples: 1, error: '', diagnostics: { width: 96, height: 64, nativeTiles: 1 } })
    expect(result.requests).toEqual([[96, 64, 1]])
    expect(result.stats.map(stats => stats.scene_reused)).toEqual([false])
    await page.evaluate(() => { window.__idleNative.camera.position.x += 2 })
    await page.waitForFunction(() => {
      const s = window.__idleNative
      return s.mode.getPathTracingStatus().error || (s.stats.length > 1 && s.mode.getPathTracingStatus().samples === 1)
    }, null, { timeout: 60000 })
    expect(await page.evaluate(() => window.__idleNative.mode.getPathTracingStatus())).toMatchObject({ state: 'tracing', samples: 1, error: '' })
    const completed = await page.evaluate(() => window.__idleNative.requests.length)
    await page.waitForTimeout(1000)
    expect(await page.evaluate(() => window.__idleNative.requests.length)).toBe(completed)
    expect(errors).toEqual([])
  } finally {
    await page.evaluate(() => {
      const s = window.__idleNative
      cancelAnimationFrame(s.raf); s.mode.setPathTracing(false); s.ui.dispose(); s.mode.deactivate()
      s.controls.dispose(); s.geometry.dispose(); s.material.dispose(); s.renderer.dispose()
    })
  }
})
