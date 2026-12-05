import { test, expect } from '@playwright/test'

// Graphics-only fixture using the application's ion overlay and Appearance
// renderer. No designs, jobs, downloads or persistent captures. The browser
// owns GL resources; configured teardown removes reports and bridge keys.
test('ion paths remain visible in Appearance raster and path-traced image exports', async ({ page }) => {
  test.setTimeout(120000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', message => { if (message.text().startsWith('ION_')) console.log(message.text()) })
  await page.route('**/ion-lighting-check', r => r.fulfill({ contentType: 'text/html', body: '<html><body></body></html>' }))
  await page.goto('/ion-lighting-check')
  const result = await page.evaluate(async () => {
    const T = await import('/node_modules/three/build/three.module.js')
    const { initMdIonPaths } = await import('/src/scene/md_ion_paths.js')
    const { createPhotoMode } = await import('/src/scene/photo_mode.js')
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(45, 1, .1, 100)
    camera.position.z = 8
    const overlay = initMdIonPaths(scene)
    overlay.setGrapheneDisplay({ visible: false })
    overlay.setData({ paths: [{ ion_serial: 1, crossing_frame: 1, direction: 1, species: 'NA',
      positions: [-2, 0, 0, 0, 0, 0, 2, 0, 0] }], pore: { radius_nm: 1, normal: [0, 0, 1] } })
    overlay.setWidth(8)
    // Include a neutral surface as a color-discrimination control.
    const marker = new T.Mesh(new T.SphereGeometry(.15, 8, 6), new T.MeshStandardMaterial({ color: 0x888888 }))
    marker.position.y = 2; scene.add(marker)
    const renderer = new T.WebGLRenderer({ preserveDrawingBuffer: true }); renderer.setSize(96, 96)
    document.body.append(renderer.domElement)
    const mode = createPhotoMode({ scene, camera, renderer, setRenderFn() {}, resetRenderFn() {}, setResizeCallback() {}, clearResizeCallback() {} })
    mode.activate(); mode.setFloor(false); mode.setOutline(false); mode.setBackground('color', '#ffffff')
    mode.setPathTraceSamples(1)
    const count = canvas => {
      const copy = document.createElement('canvas'); copy.width = canvas.width; copy.height = canvas.height
      const context = copy.getContext('2d'); context.drawImage(canvas, 0, 0)
      const pixels = context.getImageData(0, 0, copy.width, copy.height).data
      let purple = 0
      for (let i = 0; i < pixels.length; i += 4) if (pixels[i] > pixels[i + 1] + 15 && pixels[i + 2] > pixels[i + 1] + 15 && pixels[i + 2] > 40) purple++
      return purple
    }
    const render = async traced => {
      console.log('ION_RENDER_START', traced)
      mode.setPathTracing(traced)
      // With no incoming light, the colored paths must still be readable.
      if (traced) {
        mode.setKeyIntensity(0); mode.setFillIntensity(0); mode.setAmbientIntensity(0)
        mode.setStudioEnvironment(false)
      }
      const session = mode.beginFrameSession(96, 96)
      try { const pixels = count(await session.renderFrameToCanvas()); console.log('ION_RENDER_DONE', traced, pixels); return pixels } finally { await session.dispose() }
    }
    try {
      const raster = await render(false), traced = await render(true)
      return { raster, traced }
    } finally { mode.deactivate(); overlay.dispose(); marker.geometry.dispose(); marker.material.dispose(); renderer.dispose() }
  })
  console.log('ION_LIGHTING_PIXELS', result)
  expect(result.raster).toBeGreaterThan(100)
  expect(result.traced).toBeGreaterThan(100)
  expect(errors).toEqual([])
})
