import { test, expect } from '@playwright/test'
import { beadCandidates, trackConsoleErrors } from './helpers/scene_harness.js'

// Artifact inventory: native __e2e__ source, autosaves and caches live inside
// run_deformation_history_e2e.py's disposable root; its finally removes the root
// and owned processes on success/failure. No screenshots or external outputs.
for (const variant of [
  { lattice: 'SQUARE', cells: [[0, 0], [0, 1], [1, 0], [1, 1]] },
  { lattice: 'HONEYCOMB', cells: [[0, 1], [1, 1], [1, 2], [1, 3], [0, 3], [0, 2]] },
]) test(`Corner score ${variant.lattice} shows real lookup coverage, details and invalidates changed inputs`, async ({ page }, testInfo) => {
  test.setTimeout(120000)
  test.skip(!process.env.NADOC_WORKSPACE, 'Requires the isolated history launcher workspace')
  const doc = `__e2e__corner-score-${variant.lattice.toLowerCase()}`
  const errors = trackConsoleErrors(page)
  await page.setViewportSize({ width: 1500, height: 1000 })
  await page.goto(`/?doc=${doc}`)
  await page.evaluate(() => {
    window.cornerPreviewTimings = []
    new PerformanceObserver(list => window.cornerPreviewTimings.push(...list.getEntries()
      .filter(e => e.name === 'nadoc.corner.preview.full').map(e => ({ ms: e.duration, ...e.detail }))))
      .observe({ entryTypes: ['measure'] })
  })
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill(doc)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.waitForFunction(name => window.__nadocTest.store.getState().currentDesign?.metadata?.name === name, doc)
  await page.evaluate(async variant => {
    const api = await import('/src/api/client.js')
    await api.createBundle({ cells: variant.cells, lengthBp: 168,
      name: variant.name, latticeType: variant.lattice })
    window.__nadocTest.applyCameraPoseForTest({ target: [1, 1, 28], position: [70, 18, 28] })
  }, { ...variant, name: doc })
  expect(errors, 'App initialization errors').toEqual([])
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-corner').click()
  await page.locator('#corner-method').selectOption('standard')
  const popup = page.locator('.tool-popup[data-tool-panel="corner-panel"]')
  const score = popup.locator('.corner-score')
  await expect(score).toHaveText('Score: —')
  await expect(score).toHaveAttribute('title', /Coverage is not geometry validation/)
  await score.focus()
  await page.keyboard.press('Enter')
  await expect(popup.locator('#corner-score-details')).toBeVisible()
  await expect(score).toHaveAttribute('aria-expanded', 'true')
  await page.mouse.move(750, 650)
  await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().selection.level)).toBe('cluster')
  for (const point of (await beadCandidates(page)).slice(0, 25)) {
    await page.mouse.click(point.x, point.y)
    if (await page.locator('#corner-positionBp').isEnabled()) break
  }
  if (!await page.locator('#corner-positionBp').isEnabled() && process.env.NADOC_INSPECT_HANDOFF === '1') {
    console.log('Selection state', await page.evaluate(() => ({
      helices: window.__nadocTest.store.getState().currentDesign?.helices.length,
      clusters: window.__nadocTest.store.getState().currentDesign?.cluster_transforms,
      selection: window.__nadocTest.store.getState().selection,
      status: document.querySelector('[role=status]')?.textContent,
    })))
    await page.screenshot({ path: testInfo.outputPath('selection.png') })
    console.log('Selection screenshot:', testInfo.outputPath('selection.png'))
    await page.waitForTimeout(20000)
  }
  await expect(page.locator('#corner-positionBp')).toBeEnabled()
  await expect(score).toHaveText(/Score: \d+%/, { timeout: 45000 })
  await expect(popup.locator('[data-score-detail=coverage]')).toContainText(/\d+\/\d+ seam pairs/)
  if (variant.lattice === 'HONEYCOMB') {
    await expect(score).toHaveText('Score: 100%')
    await expect(score).toHaveCSS('background-color', 'rgb(220, 252, 231)')
    await expect(popup.locator('[data-score-detail=coverage]')).toContainText('compact library')
  }
  await expect(popup.locator('[data-score-detail=routing]')).toContainText('Passed native preview')
  await expect(popup.locator('[data-score-detail=geometry]')).toContainText('Passed seam and whole-model', { timeout: 60000 })
  await expect(popup.locator('[data-score-detail=geometry] .corner-score-spinner')).toBeHidden()
  const timings = await page.evaluate(() => window.cornerPreviewTimings)
  expect(timings.some(row => row.source === 'compact-library')).toBe(true)
  console.log('Corner preview browser builds:', JSON.stringify(timings))
  const value = Number((await score.textContent()).match(/\d+/)[0])
  await expect(score).toHaveAttribute('data-tone', value === 100 ? 'green' : value >= 50 ? 'yellow' : 'red')
  console.log('Native Corner score:', await score.textContent(), await popup.locator('#corner-score-details').textContent())
  // Explicitly invalid input must discard the score without another search.
  await page.locator('#corner-angleDeg').fill('180')
  await expect(score).toHaveText('Score: —')
  await expect(popup.locator('.def-btn.primary')).toBeDisabled()
  await page.locator('#corner-angleDeg').fill('90')
  await expect(popup.locator('[role=status]')).toContainText('Corner geometry checks passed.', { timeout: 60000 })
  const appliedResponse = page.waitForResponse(r => r.request().method() === 'POST' && /\/api\/design\/corner$/.test(r.url()))
  const applyStarted = Date.now()
  await popup.locator('.def-btn.primary').click()
  const applied = await (await appliedResponse).json()
  expect(applied.corner.reused_validated_geometry).toBe(true)
  expect(applied.corner_background.status).toBe('validated')
  await expect(popup).not.toBeVisible()
  console.log('Corner validated Apply browser ms:', Date.now()-applyStarted)
  const rebuilt = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const start = performance.now(), result = await api.getGeometry()
    return { ms: performance.now()-start, status: result.corner_background?.status,
      nucleotides: result.nucleotides }
  })
  expect(rebuilt.status).toBe('validated')
  expect(rebuilt.nucleotides).toEqual(applied.nucleotides)
  console.log('Corner cached browser rebuild ms:', rebuilt.ms)
  const reloadMs = await page.evaluate(async ({ doc, file }) => {
    const api = await import('/src/api/client.js')
    if (!await api.saveDesignToWorkspace(`${doc}.nadoc`)) throw new Error('Save failed')
    const start = performance.now()
    if (!await api.loadDesign(file)) throw new Error(`Reload failed: ${api.lastErrorMessage()}`)
    return performance.now()-start
  }, { doc, file: `${process.env.NADOC_WORKSPACE}/${doc}.nadoc` })
  await page.waitForFunction(() => window.__nadocTest?.store.getState().currentGeometry?.some(n => n.corner_inserts))
  console.log('Corner browser file reload ms:', reloadMs)
  if (process.env.NADOC_INSPECT_HANDOFF === '1') {
    await page.evaluate(() => window.__nadocTest.applyCameraPoseForTest({ target: [12, 4, 18], position: [65, 65, 95] }))
    await page.screenshot({ path: testInfo.outputPath('reloaded-corner.png') })
    console.log('Reloaded corner screenshot:', testInfo.outputPath('reloaded-corner.png'))
    await page.waitForTimeout(20000)
  }
  expect(errors).toEqual([])
})
