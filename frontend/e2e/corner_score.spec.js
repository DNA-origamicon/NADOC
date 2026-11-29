import { test, expect } from '@playwright/test'
import { beadCandidates, trackConsoleErrors } from './helpers/scene_harness.js'

// Artifact inventory: native __e2e__ source, autosaves and caches live inside
// run_deformation_history_e2e.py's disposable root; its finally removes the root
// and owned processes on success/failure. No screenshots or external outputs.
for (const variant of [
  { lattice: 'SQUARE', cells: [[0, 0], [0, 1], [1, 0], [1, 1]] },
  { lattice: 'HONEYCOMB', cells: [[0, 1], [1, 1], [1, 2], [1, 3], [0, 3], [0, 2]] },
]) test(`Corner score ${variant.lattice} shows real lookup coverage, details and invalidates changed inputs`, async ({ page }) => {
  test.setTimeout(120000)
  const errors = trackConsoleErrors(page)
  await page.setViewportSize({ width: 1500, height: 1000 })
  await page.goto('/?doc=__e2e__corner-score')
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner-score')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.evaluate(async variant => {
    const api = await import('/src/api/client.js')
    await api.createBundle({ cells: variant.cells, lengthBp: 168,
      name: '__e2e__corner-score', latticeType: variant.lattice })
    window.__nadocTest.applyCameraPoseForTest({ target: [1, 1, 28], position: [70, 18, 28] })
  }, variant)
  expect(errors, 'App initialization errors').toEqual([])
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-corner').click()
  const popup = page.locator('.tool-popup[data-tool-panel="corner-panel"]')
  const score = popup.locator('.corner-score')
  await expect(score).toHaveText('Score: —')
  await expect(score).toHaveAttribute('title', /Coverage is not geometry validation/)
  await score.focus()
  await page.keyboard.press('Enter')
  await expect(popup.locator('#corner-score-details')).toBeVisible()
  await expect(score).toHaveAttribute('aria-expanded', 'true')
  await page.mouse.move(750, 650)
  for (const point of (await beadCandidates(page)).slice(0, 25)) {
    await page.mouse.click(point.x, point.y)
    if (await page.locator('#corner-positionBp').isEnabled()) break
  }
  await expect(page.locator('#corner-positionBp')).toBeEnabled()
  await expect(score).toHaveText(/Score: \d+%/, { timeout: 45000 })
  await expect(popup.locator('[data-score-detail=coverage]')).toContainText(/\d+\/\d+ seam pairs/)
  if (variant.lattice === 'HONEYCOMB') {
    await expect(score).toHaveText('Score: 100%')
    await expect(score).toHaveCSS('background-color', 'rgb(220, 252, 231)')
    await expect(popup.locator('[data-score-detail=coverage]')).toContainText('HC 6HB + platform')
  }
  await expect(popup.locator('[data-score-detail=routing]')).toContainText('Passed native preview')
  await expect(popup.locator('[data-score-detail=geometry]')).toContainText('after Apply')
  await expect(popup.locator('[data-score-detail=geometry] .corner-score-spinner')).toBeVisible()
  const value = Number((await score.textContent()).match(/\d+/)[0])
  await expect(score).toHaveAttribute('data-tone', value === 100 ? 'green' : value >= 50 ? 'yellow' : 'red')
  console.log('Native Corner score:', await score.textContent(), await popup.locator('#corner-score-details').textContent())
  // Explicitly invalid input must discard the score without another search.
  await page.locator('#corner-angleDeg').fill('180')
  await expect(score).toHaveText('Score: —')
  await expect(popup.locator('.def-btn.primary')).toBeDisabled()
  await popup.getByRole('button', { name: 'Cancel', exact: true }).click()
  await expect(popup).not.toBeVisible()
  expect(errors).toEqual([])
})
