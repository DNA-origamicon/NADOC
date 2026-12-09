import { test, expect } from '@playwright/test'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { inspectViewport } from './helpers/viewport_validation.js'

// Persistent inventory: launcher-owned scratch contains the input byte copy,
// any identity migrations, project/session files, browser profile, native/Vite
// caches and credentials. Launcher finally reaps processes then removes it all.
// Only the explicitly selected report directory receives JSON + review PNGs;
// review and remove those PNGs after each run. The original file is read-only.
test('cold file click reaches a visible editable part within five seconds', async ({ page }) => {
  const sourcePath = process.env.NADOC_PART_OPEN_SOURCE
  const output = process.env.NADOC_PART_OPEN_REPORT
  if (!output || !path.isAbsolute(output)) throw Error('NADOC_PART_OPEN_REPORT must be an owned absolute report directory')
  mkdirSync(output, { recursive: true })
  const original = readFileSync(sourcePath), digest = data => createHash('sha256').update(data).digest('hex')
  const source = JSON.parse(original), errors = [], requests = [], starts = new Map()
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => { if (new URL(request.url()).pathname.startsWith('/api/')) starts.set(request, Date.now()) })
  page.on('response', async response => {
    const started = starts.get(response.request())
    if (started == null) return
    requests.push({ path: new URL(response.url()).pathname, msToHeaders: Date.now() - started,
      status: response.status(), timing: response.headers()['server-timing'], cache: response.headers()['x-nadoc-display-cache'] })
  })
  const cdp = await page.context().newCDPSession(page)
  await cdp.send('Network.enable')
  await cdp.send('Network.setCacheDisabled', { cacheDisabled: true })
  await page.addInitScript(() => {
    localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false }))
    performance.setResourceTimingBufferSize(10000)
    document.addEventListener('click', event => {
      if (!event.target.closest('.lib-file-row') || window.__coldOpenClick != null) return
      window.__coldOpenClick = performance.now()
      const poll = () => {
        const t = window.__nadocTest, state = t?.store.getState()
        const covered = !document.getElementById('welcome-screen')?.classList.contains('hidden')
          || document.getElementById('file-load-progress')?.classList.contains('visible')
          || document.getElementById('op-progress')?.classList.contains('visible')
        if (state?.currentGeometry?.length && !covered && t.getDesignRenderer()?.getBackboneEntries()?.length) {
          requestAnimationFrame(() => { window.__coldOpenReady = performance.now() })
        } else requestAnimationFrame(poll)
      }
      requestAnimationFrame(poll)
    }, true)
  })
  let report = { source: path.basename(sourcePath), sha256: digest(original), features: source.feature_log.length,
    cold: 'new backend, browser/profile, empty display/Vite caches, HTTP cache disabled; OS disk cache not flushed' }
  try {
    await page.goto('/?desktop-debug=1', { waitUntil: 'commit' })
    const row = page.locator('.lib-file-row').filter({ hasText: path.basename(sourcePath, '.nadoc') }).first()
    await expect(row).toBeVisible({ timeout: 30000 })
    await row.click()
    await page.waitForFunction(() => window.__coldOpenReady != null, null, { timeout: 150000 })
    report = { ...report, ...await page.evaluate(() => {
      const t = window.__nadocTest, gl = document.querySelector('#canvas').getContext('webgl2')
      const ext = gl?.getExtension('WEBGL_debug_renderer_info')
      return { clickToReadyMs: window.__coldOpenReady - window.__coldOpenClick,
        renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown',
        loads: window.nadocDesktopDiagnostics?.loads(), operations: window.__nadocOperationTimings,
        resources: performance.getEntriesByType('resource').filter(e => new URL(e.name).pathname.startsWith('/api/'))
          .map(e => ({ path: new URL(e.name).pathname, startMs: e.startTime - window.__coldOpenClick,
            durationMs: e.duration, bytes: e.decodedBodySize })),
        designId: t.store.getState().currentDesign.id, featureCount: t.store.getState().currentDesign.feature_log.length }
    }) }
    await page.screenshot({ path: path.join(output, 'first-displayed.png') })
    report.clickToScreenshotMs = await page.evaluate(() => performance.now() - window.__coldOpenClick)
    // A real viewport gesture must work immediately after opening.
    const point = await page.evaluate(() => window.__nadocTest.getBackboneBeadScreenPositions(500)
      .find(p => document.elementFromPoint(p.x, p.y)?.id === 'canvas'))
    expect(point, 'visible editable base').toBeTruthy()
    await page.mouse.click(point.x, point.y)
    await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().selection?.items?.length ?? 0)).toBeGreaterThan(0)
    report.selectionWorks = true
    report.clickToSelectionConfirmedMs = await page.evaluate(() => performance.now() - window.__coldOpenClick)
    // Improve the review view only AFTER recording the unchanged initial view
    // and real selection timing. Look along the model's thinnest dimension.
    report.reviewCamera = await page.evaluate(() => {
      const t = window.__nadocTest, rows = t.store.getState().currentGeometry
      const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity]
      for (const n of rows) n.backbone_position.forEach((v, i) => { lo[i] = Math.min(lo[i], v); hi[i] = Math.max(hi[i], v) })
      const span = hi.map((v, i) => v - lo[i]), normal = span.indexOf(Math.min(...span))
      const target = hi.map((v, i) => (v + lo[i]) / 2), position = [...target], up = [0, 0, 0]
      position[normal] += Math.max(...span) * 1.8
      up[normal === 2 ? 1 : 2] = 1
      const pose = { target, position, up }
      t.applyCameraPoseForTest(pose)
      return pose
    })
    const evidence = await inspectViewport(page)
    report.viewport = { status: evidence.status, modelPoints: evidence.modelPoints,
      renderedInstances: evidence.renderedInstances, supportedPixels: evidence.supportedPixels }
    await page.screenshot({ path: path.join(output, 'opened.png') })
    expect(evidence.status).toBe('visible')
    if (process.env.NADOC_PART_OPEN_VERIFY_BACKGROUND === '1') {
      const extensionsOnly = !source.feature_log.some(f => f.op_kind === 'corner'
        || (f.op_kind === 'cluster-join' && ['corner', 'corner_t', 'end_to_side'].includes(f.params?.method)))
      await page.waitForFunction(extensionsOnly => window.__nadocTest.store.getState().currentGeometry
        .some(n => extensionsOnly ? n.extension_id && n.slab_position != null
          : n.placement_source === 'corner-seam-o5-v1'), extensionsOnly, { timeout: 120000 })
      report.background = await page.evaluate(async () => {
        const { docHeaders } = await import('/src/shared/doc_id.js')
        const { readGeometryResponse } = await import('/src/viewer/native_geometry_binary.js')
        const { expandCompactNucleotides } = await import('/src/viewer/geometry_codec.js')
        const response = await fetch('/api/design/geometry?wire_format=ndgb1', { headers: docHeaders() })
        if (!response.ok) throw Error('Native geometry comparison failed')
        const native = await readGeometryResponse(response), state = window.__nadocTest.store.getState()
        const poses = rows => rows.map(n => JSON.stringify([n.helix_id, n.bp_index, n.direction,
          n.strand_id, n.backbone_position, n.base_position, n.slab_position, n.slab_quaternion,
          n.corner_inserts ?? null])).sort()
        return { elapsedMs: performance.now() - window.__coldOpenClick,
          exactNativePoses: JSON.stringify(poses(state.currentGeometry)) ===
            JSON.stringify(poses(expandCompactNucleotides(native.nucleotides_compact))),
          featureCount: state.currentDesign.feature_log.length, designId: state.currentDesign.id }
      })
      expect(report.background.exactNativePoses).toBe(true)
      expect(report.background.featureCount).toBe(source.feature_log.length)
      expect(report.background.designId).toBe(report.designId)
      await page.screenshot({ path: path.join(output, 'native-completed.png') })
    }
    // Negative controls run outside the measured load/interaction interval.
    const camera = await page.evaluate(() => ({ position: window.__nadocTest.camera.position.toArray(),
      target: window.__nadocTest.controls.target.toArray(), up: window.__nadocTest.camera.up.toArray() }))
    await page.evaluate(pose => window.__nadocTest.applyCameraPoseForTest({ ...pose,
      position: pose.position.map((v, i) => v + (i === 0 ? 100000 : 0)),
      target: pose.target.map((v, i) => v + (i === 0 ? 100000 : 0)) }), camera)
    expect((await inspectViewport(page)).status).toBe('out-of-view')
    await page.evaluate(pose => window.__nadocTest.applyCameraPoseForTest(pose), camera)
    expect((await inspectViewport(page)).status).toBe('visible')
    await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      await api.createDesign('__e2e__cold-open-empty-control')
    })
    await page.waitForFunction(() => window.__nadocTest.store.getState().currentDesign?.metadata?.name === '__e2e__cold-open-empty-control')
    expect((await inspectViewport(page)).status).toBe('empty-model')
    report.visualControls = ['out-of-view', 'restored-visible', 'empty-model']
    expect(report.featureCount).toBe(source.feature_log.length)
    expect(errors).toEqual([])
    expect(report.renderer).not.toMatch(/swiftshader|llvmpipe|software|unknown/i)
    if (process.env.NADOC_PART_OPEN_BASELINE !== '1') {
      expect(report.clickToReadyMs).toBeLessThan(5000)
      expect(report.clickToScreenshotMs).toBeLessThan(5000)
      expect(report.clickToSelectionConfirmedMs).toBeLessThan(5000)
    }
  } catch (error) {
    report.failure = error.message
    try {
      await page.screenshot({ path: path.join(output, 'failure.png'), timeout: 5000 })
      report.failureState = await page.evaluate(() => ({
        design: window.__nadocTest?.store.getState().currentDesign?.metadata?.name,
        geometry: window.__nadocTest?.store.getState().currentGeometry?.length,
        error: window.__nadocTest?.store.getState().lastError,
        loadDialog: document.getElementById('file-load-progress')?.textContent,
      }))
    } catch { /* Preserve the original failure if the browser has already closed. */ }
    throw error
  } finally {
    report.requests = requests; report.errors = errors
    report.originalUnchanged = digest(readFileSync(sourcePath)) === digest(original)
    writeFileSync(path.join(output, 'timing.json'), JSON.stringify(report, null, 2))
    console.log('COLD_PART_OPEN', JSON.stringify({ ...report, requests: undefined, resources: undefined, operations: undefined }))
    expect(report.originalUnchanged).toBe(true)
  }
})
