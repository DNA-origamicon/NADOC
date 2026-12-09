/** Persistent inventory: document session (__e2e__ prefix, finally + global
 * teardown), isolated launcher workspace/cache/profile (launcher finally),
 * screenshots (Playwright output only). Autosave is disabled before boot. */
import { test, expect } from '@playwright/test'
import { trackConsoleErrors } from './helpers/scene_harness.js'
import { existsSync, readFileSync } from 'node:fs'
import { measureFeatureDeletion } from './helpers/feature_deletion_measure.js'
import { inspectViewport } from './helpers/viewport_validation.js'

test('feature click, toggle, range, highlight and atomic delete in the running app', async ({ page, request }, info) => {
  test.setTimeout(120000)
  const api = process.env.NADOC_E2E_API_BASE
  const doc = '__e2e__feature_selection', headers = { 'X-NADOC-Doc': doc }
  const post = async (path, data) => {
    const response = await request.post(`${api}/api${path}`, { headers, data })
    expect(response.ok(), await response.text()).toBe(true)
    return response.json()
  }
  const errors = trackConsoleErrors(page), requests = []
  try {
    await post('/design', { name: doc, lattice_type: 'SQUARE' })
    const built = await post('/design/bundle', { cells: [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2]],
      length_bp: 32, name: doc, lattice_type: 'SQUARE', ligate_adjacent: false })
    const scaffolds = built.design.strands.filter(s => s.strand_type === 'scaffold')
    for (const strand of scaffolds.slice(0, 3))
      await post('/design/assign-scaffold-sequence', { strand_id: strand.id, custom_sequence: 'A'.repeat(32) })
    await page.addInitScript(() => localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false })))
    await page.setViewportSize({ width: 1600, height: 1000 })
    await page.goto(`/?doc=${doc}&readiness=simulation`)
    await page.waitForFunction(() => window.__nadocTest?.getDesignRenderer()?.getBackboneEntries()?.length > 0)
    if (!await page.locator('#feature-log-panel-body').isVisible())
      await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
    await page.mouse.move(1100, 450)
    await page.mouse.wheel(0, 350)
    await page.waitForTimeout(250)
    const row = n => page.locator(`#fl-list [data-fl-row="${n}"]`)
    const selected = () => page.locator('#fl-list [aria-selected="true"]')
    expect((await inspectViewport(page)).status).toBe('visible')
    await page.screenshot({ path: info.outputPath('feature-off.png') })
    page.on('request', req => { if (req.url().includes('/api/')) requests.push(req.url()) })
    await row(2).click()
    await expect(row(2)).toBeFocused()
    await expect(selected()).toHaveCount(1)
    const highlighted = await page.evaluate(() => window.__nadocTest.scene.getObjectByName('feature-log-highlights')?.children.filter(child => child.visible).map(child => child.name))
    expect(highlighted).toEqual(['2'])
    await page.screenshot({ path: info.outputPath('feature-on.png') })
    const viewport = await page.locator('#canvas').boundingBox()
    await page.locator('#canvas').click({ position: { x: viewport.width / 2, y: 150 }, timeout: 10000 })
    await expect(selected()).toHaveCount(0)
    expect(await page.evaluate(() => window.__nadocTest.scene.getObjectByName('feature-log-highlights')
      ?.children.filter(child => child.visible).length)).toBe(0)
    await page.screenshot({ path: info.outputPath('feature-click-away.png') })
    await row(2).click()
    await row(4).click({ modifiers: ['Control'] })
    await expect(selected()).toHaveCount(2)
    await row(4).click({ modifiers: ['Control'] })
    await expect(selected()).toHaveCount(1)
    await row(2).click()
    await row(4).click({ modifiers: ['Shift'] })
    await expect(selected()).toHaveCount(3)
    expect(requests.filter(url => /features\/seek|geometry/.test(url))).toEqual([])
    const timings = await page.evaluate(() => {
      const list = document.querySelector('#fl-list'), values = []
      for (let i = 0; i < 20; i++) {
        list.querySelector(`[data-fl-row="${2 + i % 3}"]`).click()
        values.push(Number(list.dataset.selectionMs))
      }
      return values
    })
    await row(2).click()
    await row(4).click({ modifiers: ['Shift'] })
    const start = performance.now()
    await page.keyboard.press('Delete')
    await expect(row(2)).toHaveCount(0)
    const deletionMs = performance.now() - start
    await page.keyboard.press('Control+z')
    await expect(row(4)).toBeVisible()
    await page.screenshot({ path: info.outputPath('feature-cleared.png') })
    const camera = await page.evaluate(() => window.__nadocTest.camera.position.toArray())
    await page.evaluate(() => { window.__nadocTest.camera.position.x += 100000; window.__nadocTest.controls.target.x += 100000 })
    expect((await inspectViewport(page)).status).toBe('out-of-view')
    await page.evaluate(position => {
      window.__nadocTest.camera.position.fromArray(position)
      window.__nadocTest.controls.target.x -= 100000
    }, camera)
    expect((await inspectViewport(page)).status).toBe('visible')
    await row(1).click()
    await row(4).click({ modifiers: ['Shift'] })
    await page.keyboard.press('Delete')
    await expect(row(1)).toHaveCount(0)
    expect((await inspectViewport(page)).status).toBe('empty-model')
    await page.keyboard.press('Control+z')
    await expect(row(4)).toBeVisible()
    expect((await inspectViewport(page)).status).toBe('visible')
    console.log('FEATURE_SELECTION_UI', JSON.stringify({ timings, deletionMs, maximumSelectionMs: Math.max(...timings) }))
    expect(Math.max(...timings)).toBeLessThan(10)
    expect(errors, errors.join('\n')).toEqual([])
  } finally {
    await request.delete(`${api}/api/documents/${doc}`)
    const list = await (await request.get(`${api}/api/documents`)).json()
    expect(list.documents.some(d => d.doc_id === doc)).toBe(false)
  }
})

test('Nvidia feature selection latency with rendered geometry', async ({ page, request }, info) => {
  test.setTimeout(360000)
  const path = new URL('../../.nadoc-workspace/Nvidia v10.nadoc', import.meta.url)
  test.skip(!existsSync(path), 'Local Nvidia stress fixture is unavailable')
  const original = readFileSync(path, 'utf8')
  const featureCount = JSON.parse(original).feature_log.length
  const commandCount = JSON.parse(original).feature_log.reduce((sum, row) => sum + (row.children?.length || 1), 0)
  const api = process.env.NADOC_E2E_API_BASE, doc = '__e2e__feature_selection_nvidia'
  const headers = { 'X-NADOC-Doc': doc }, errors = trackConsoleErrors(page)
  try {
    await page.addInitScript(() => localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false })))
    const response = await request.post(`${api}/api/design/import`, { headers, data: { content: original }, timeout: 120000 })
    expect(response.ok(), await response.text()).toBe(true)
    await page.setViewportSize({ width: 1600, height: 1000 })
    await page.goto(`/?doc=${doc}&readiness=simulation`)
    await page.waitForFunction(() => window.__nadocTest?.getDesignRenderer()?.getBackboneEntries()?.length > 0, null, { timeout: 150000 })
    if (!await page.locator('#feature-log-panel-body').isVisible())
      await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
    await expect(page.locator(`#fl-list [data-fl-row="${featureCount}"]`)).toBeAttached({ timeout: 30000 })
    const result = await page.evaluate(featureCount => {
      const list = document.querySelector('#fl-list'), times = []
      for (const row of [1, 2, featureCount, 2, featureCount, 1, 2, featureCount, 1]) {
        list.querySelector(`[data-fl-row="${row}"]`).click()
        times.push({ row, milliseconds: Number(list.dataset.selectionMs) })
      }
      list.querySelector('[data-fl-row="1"]').click()
      list.querySelector(`[data-fl-row="${featureCount}"]`).dispatchEvent(new MouseEvent('click', { bubbles: true, shiftKey: true }))
      times.push({ gesture: 'range-all', milliseconds: Number(list.dataset.selectionMs) })
      list.querySelector(`[data-fl-row="${featureCount - 1}"]`).dispatchEvent(new MouseEvent('click', { bubbles: true, ctrlKey: true }))
      times.push({ gesture: 'toggle', milliseconds: Number(list.dataset.selectionMs) })
      const gl = document.querySelector('#canvas').getContext('webgl2')
      const debug = gl.getExtension('WEBGL_debug_renderer_info')
      return { featureCount, times, beads: window.__nadocTest.getDesignRenderer().getBackboneEntries().length,
        graphics: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) }
    }, featureCount)
    console.log('NVIDIA_FEATURE_HIGHLIGHT_UI', JSON.stringify(result))
    await page.screenshot({ path: info.outputPath('nvidia-feature-on.png') })
    await page.locator(`#fl-list [data-fl-row="${featureCount}"]`).click()
    result.paint = await measureFeatureDeletion(page)
    console.log('NVIDIA_DELETE_PAINT', JSON.stringify(result))
    await page.keyboard.press('Control+z')
    await expect(page.locator(`#fl-list [data-fl-row="${featureCount}"]`)).toBeAttached({ timeout: 60000 })
    result.additionalDeletes = []
    for (const [label, key] of [['color', `${featureCount}.5`], ['routing', `${featureCount}.0`], ['sequence', '70']]) {
      if (key.includes('.') && !await page.locator(`#fl-list [data-fl-row="${key}"]`).count())
        await page.locator(`#fl-list [data-fl-row="${featureCount}"] [data-fl-action="expand"]`).click()
      await page.locator(`#fl-list [data-fl-row="${key}"]`).click()
      const measurement = await measureFeatureDeletion(page)
      result.additionalDeletes.push({ label, ...measurement })
      console.log('NVIDIA_ADDITIONAL_DELETE', JSON.stringify({ label, ...measurement }))
      await page.keyboard.press('Control+z')
      await page.waitForFunction(count => window.__nadocTest.store.getState().currentDesign.feature_log
        .reduce((sum, row) => sum + (row.children?.length || 1), 0) === count, commandCount, { timeout: 60000 })
      await expect(page.locator(`#fl-list [data-fl-row="${key}"]`)).toBeAttached({ timeout: 60000 })
    }
    if (process.env.NADOC_FEATURE_DELETE_BUDGET_MS) {
      const budget = Number(process.env.NADOC_FEATURE_DELETE_BUDGET_MS)
      expect(result.paint.done).toBeLessThan(budget)
      for (const row of result.additionalDeletes) expect(row.done, row.label).toBeLessThan(budget)
    }
    console.log('NVIDIA_FEATURE_SELECTION_UI', JSON.stringify(result))
    expect(Math.max(...result.times.map(row => row.milliseconds))).toBeLessThan(10)
    expect(errors, errors.join('\n')).toEqual([])
  } finally {
    await request.delete(`${api}/api/documents/${doc}`)
    expect(readFileSync(path, 'utf8')).toBe(original)
    const list = await (await request.get(`${api}/api/documents`)).json()
    expect(list.documents.some(d => d.doc_id === doc)).toBe(false)
  }
})

test('cadnano feature highlights, range selection and Delete', async ({ page, request }, info) => {
  test.setTimeout(90000)
  const api = process.env.NADOC_E2E_API_BASE, doc = '__e2e__feature_selection_cadnano'
  const headers = { 'X-NADOC-Doc': doc }, errors = trackConsoleErrors(page)
  const post = async (path, data) => {
    const response = await request.post(`${api}/api${path}`, { headers, data })
    expect(response.ok(), await response.text()).toBe(true)
    return response.json()
  }
  try {
    await post('/design', { name: doc, lattice_type: 'SQUARE' })
    const built = await post('/design/bundle', { cells: [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2]],
      length_bp: 32, name: doc, lattice_type: 'SQUARE', ligate_adjacent: false })
    for (const strand of built.design.strands.filter(s => s.strand_type === 'scaffold').slice(0, 2))
      await post('/design/assign-scaffold-sequence', { strand_id: strand.id, custom_sequence: 'A'.repeat(32) })
    await page.addInitScript(() => localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false })))
    await page.goto(`/cadnano-editor.html?doc=${doc}`)
    await page.locator('.cn-tab-btn[data-tab="feature-log"]').click()
    const row = n => page.locator(`#fl-list [data-fl-row="${n}"]`)
    await expect(row(3)).toBeVisible()
    const off = await page.locator('#pathview-canvas').screenshot()
    await row(2).click()
    await expect(row(2)).toHaveAttribute('aria-selected', 'true')
    const on = await page.locator('#pathview-canvas').screenshot()
    expect(on.equals(off)).toBe(false)
    await page.screenshot({ path: info.outputPath('cadnano-feature-on.png') })
    const timing = await page.locator('#fl-list').getAttribute('data-selection-ms')
    expect(Number(timing)).toBeLessThan(10)
    await row(3).click({ modifiers: ['Shift'] })
    await expect(page.locator('#fl-list [aria-selected="true"]')).toHaveCount(2)
    await page.locator('#pathview-canvas').click({ position: { x: 800, y: 500 } })
    await expect(page.locator('#fl-list [aria-selected="true"]')).toHaveCount(0)
    expect((await page.locator('#pathview-canvas').screenshot()).equals(off)).toBe(true)
    expect(await page.evaluate(() => window.getSelection().toString())).toBe('')
    await page.screenshot({ path: info.outputPath('cadnano-feature-cleared.png') })
    // Clicking away clears the old Shift anchor as well as the highlight.
    await row(3).click({ modifiers: ['Shift'] })
    await expect(page.locator('#fl-list [aria-selected="true"]')).toHaveCount(1)
    await row(2).click()
    await row(3).click({ modifiers: ['Shift'] })
    await page.keyboard.press('Delete')
    await expect(row(2)).toHaveCount(0)
    await page.keyboard.press('Control+z')
    await expect(row(3)).toBeVisible()
    expect(errors, errors.join('\n')).toEqual([])
    console.log('CADNANO_FEATURE_SELECTION_UI', JSON.stringify({ selectionMs: Number(timing) }))
  } finally {
    await request.delete(`${api}/api/documents/${doc}`)
    const list = await (await request.get(`${api}/api/documents`)).json()
    expect(list.documents.some(d => d.doc_id === doc)).toBe(false)
  }
})
