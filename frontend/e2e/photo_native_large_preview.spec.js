import { test, expect } from '@playwright/test'
import { guardNativeLease } from './native_lease_guard.js'

// Graphics only: no documents, jobs or downloads. afterEach releases the exact
// native lease on failure; API teardown owns nadoc-optix-* scratch cleanup.
guardNativeLease(test)
test('native Appearance preview retains full 2560x1440 resolution without EM', async ({ page }) => {
  test.skip(!process.env.NADOC_TEST_OPTIX, 'Explicit native GPU check')
  test.setTimeout(180000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/native-large-preview-check', route => route.fulfill({ contentType: 'text/html', body: '<html><body></body></html>' }))
  await page.goto('/native-large-preview-check')
  await page.evaluate(async () => {
    const T = await import('/node_modules/three/build/three.module.js')
    const { createPhotoMode } = await import('/src/scene/photo_mode.js')
    const { initPhotoPanel } = await import('/src/ui/photo_panel.js')
    await import('/src/styles/components.css')
    const html = new DOMParser().parseFromString(await (await fetch('/')).text(), 'text/html')
    const panel = html.getElementById('photo-settings'); panel.disabled = false; document.body.append(panel)
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(45, 2560 / 1440, .1, 100)
    camera.position.z = 6
    const geometry = new T.SphereGeometry(1, 16, 12), material = new T.MeshPhysicalMaterial({ color: 0xdd6655, roughness: .3 })
    scene.add(new T.Mesh(geometry, material), new T.AmbientLight(0xffffff, .5))
    const renderer = new T.WebGLRenderer(); renderer.setPixelRatio(1); renderer.setSize(2560, 1440)
    document.body.append(renderer.domElement)
    let draw = () => renderer.render(scene, camera)
    const mode = createPhotoMode({ scene, camera, renderer, setRenderFn: fn => draw = fn, resetRenderFn: () => draw = () => renderer.render(scene, camera), setResizeCallback() {}, clearResizeCallback() {} })
    const ui = initPhotoPanel(mode); mode.activate(); ui.onEnter(); mode.setPathTraceSamples(1)
    const state = window.__largeNative = { mode, ui, geometry, material, renderer, requests: [], stats: [] }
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
    const animate = () => { draw(); state.raf = requestAnimationFrame(animate) }; animate()
  })
  try {
    await page.locator('#photo-advanced > summary').click()
    await page.locator('#photo-trace-preview-backend').selectOption('optix')
    await page.locator('#photo-path-tracing').check()
    await page.waitForFunction(() => {
      const status = window.__largeNative.mode.getPathTracingStatus()
      return status.samples === 1 || status.error
    }, null, { timeout: 120000 })
    const result = await page.evaluate(() => ({ status: window.__largeNative.mode.getPathTracingStatus(), requests: window.__largeNative.requests, stats: window.__largeNative.stats }))
    expect(result.status).toMatchObject({ backend: 'optix', samples: 1, error: '', diagnostics: { width: 2560, height: 1440, nativeTiles: 2 } })
    expect(result.requests).toEqual([[2048, 1440, 1], [512, 1440, 1]])
    expect(result.stats.map(stats => stats.scene_reused)).toEqual([false, true])
    expect(errors).toEqual([])
  } finally {
    await page.evaluate(() => {
      const s = window.__largeNative
      cancelAnimationFrame(s.raf); s.mode.setPathTracing(false); s.ui.dispose(); s.mode.deactivate()
      s.geometry.dispose(); s.material.dispose(); s.renderer.dispose()
    })
  }
})
