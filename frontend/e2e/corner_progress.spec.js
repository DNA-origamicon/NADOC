import { test, expect } from '@playwright/test'
import { beadCandidates, trackConsoleErrors } from './helpers/scene_harness.js'

// All authored parts/revision stores use __e2e__ names in the launcher's owned
// workspace. Screenshots are in testInfo.outputPath; outer finally removes all.
for (const angle of [80, 82]) test(`Corner Apply closes before backend completion at ${angle} degrees`, async ({ page }, testInfo) => {
  test.setTimeout(180000)
  const errors = trackConsoleErrors(page)
  await page.setViewportSize({ width: 1500, height: 1000 })
  await page.goto('/?doc=__e2e__corner-progress')
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner-progress')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    await api.createBundle({ cells: [[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]], lengthBp: 203,
      name: '__e2e__corner-progress', latticeType: 'SQUARE' })
    window.__nadocTest.applyCameraPoseForTest({ target: [1, 1, 34], position: [70, 18, 34] })
  })
  console.log('Corner progress: native source created')
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-corner').click()
  await page.locator('#corner-method').selectOption('standard')
  await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().selection.level)).toBe('cluster')
  await page.mouse.move(750, 650)
  for (const point of (await beadCandidates(page)).slice(0, 25)) {
    await page.mouse.click(point.x, point.y)
    if (await page.locator('#corner-positionBp').isEnabled()) break
  }
  const popup = page.locator('.tool-popup[data-tool-panel="corner-panel"]')
  await expect(popup).toBeVisible()
  await expect(page.locator('#corner-positionBp')).toBeEnabled()
  console.log('Corner progress: cluster selected')
  await page.locator('#corner-positionBp').fill('100')
  await page.locator('#corner-angleDeg').fill(String(angle))
  await page.evaluate(() => {
    window.__cornerEvents = []
    window.addEventListener('nadoc:corner-validation', event => window.__cornerEvents.push(event.detail))
    window.__cornerStart = null
    document.querySelector('.tool-popup[data-tool-panel="corner-panel"] .def-btn.primary')
      .addEventListener('click', () => { window.__cornerStart = performance.now() }, { once: true, capture: true })
    window.__cornerStages = []
    const panel = document.getElementById('corner-panel')
    window.__cornerProgressObserver = new MutationObserver(() => {
      if (!panel.querySelector('fieldset').disabled) return
      window.__cornerStages.push(panel.querySelector('[role=status]').textContent + ' ' +
        panel.querySelector('[data-ref=corner-progress-detail]').textContent)
    })
    window.__cornerProgressObserver.observe(panel, { subtree: true, childList: true, characterData: true })
  })
  const appliedResponse = page.waitForResponse(r => r.url().endsWith('/api/design/corner') && r.request().method() === 'POST')
  await popup.locator('.def-btn.primary').click()
  await expect(popup).not.toBeVisible({ timeout: 120000 })
  const frontendSeconds = await page.evaluate(() => {
    if (window.__cornerStart === null) throw new Error('Apply click was not observed')
    return (performance.now() - window.__cornerStart) / 1000
  })
  await expect(page.getByTestId('corner-background-status')).toBeVisible()
  const editing = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const before = performance.now()
    await api.updateMetadata({ name: '__e2e__corner-edited-while-checking' }, { skipGeometry: true })
    return { seconds: (performance.now() - before) / 1000, name: window.__nadocTest.store.getState().currentDesign.metadata.name }
  })
  expect(editing.name).toBe('__e2e__corner-edited-while-checking')
  await expect.poll(() => page.evaluate(() => window.__cornerEvents.some(e => ['validated', 'issues'].includes(e.status))), { timeout: 120000 }).toBe(true)
  const events = await page.evaluate(() => window.__cornerEvents)
  const final = events.at(-1)
  const backendSeconds = await page.evaluate(at => (at - window.__cornerStart) / 1000, final.atMs)
  expect(backendSeconds).toBeGreaterThan(frontendSeconds)
  expect(final.status).toBe('validated')
  await expect(page.getByTestId('corner-background-status')).not.toBeVisible()
  await page.screenshot({ path: testInfo.outputPath(`corner-${angle}-completed.png`) })
  console.log('CORNER_COMPLETION', JSON.stringify({ angle, frontendSeconds, backendSeconds, editSeconds: editing.seconds, events }))
  const applied = await (await appliedResponse).json()
  expect(applied.corner.reused_preview).toBe(true)
  const stages = await page.evaluate(() => {
    window.__cornerProgressObserver.disconnect()
    return window.__cornerStages
  })
  expect(stages.some(s => s.includes('Committing Corner and feature history'))).toBe(true)
  expect(stages.some(s => s.includes('Updating design and visualization'))).toBe(true)
  const percentages = stages.map(s => Number(s.match(/^(\d+)%/)?.[1])).filter(Number.isFinite)
  expect(percentages).toEqual([...percentages].sort((a, b) => a - b))
  expect(await page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.filter(f => f.op_kind === 'corner').length)).toBe(1)
  expect(errors).toEqual([])
  console.log('Observed Corner stages:', JSON.stringify([...new Set(stages)]))
  if (process.env.NADOC_REVIEW_INSPECTION_MS) await page.waitForTimeout(Number(process.env.NADOC_REVIEW_INSPECTION_MS))
})
