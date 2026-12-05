import { test, expect } from '@playwright/test'

// Read-only legacy input. No design edits/saves, jobs, or downloads. Session cache
// is disabled by the config; global teardown removes bridge credentials/playback
// scratch, and the cleanup reporter removes Playwright output after failures too.
test('field presentation settings across simulation engines', async ({ page }, testInfo) => {
  test.setTimeout(300000)
  page.setDefaultTimeout(15000)
  await page.goto('/?doc=__e2e__efield-presentation&open=1hb_efield_test.nadoc')
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/, { timeout: 60000 })
  await page.waitForFunction(() => !!window.__nadocTest)
  if (!await page.locator('.engine-selector-btn[data-engine="oxdna"]').isVisible()) {
    await page.locator('[data-tab="dynamics"]').click()
  }
  const overlay = page.locator('.efield-presentation-overlay')
  for (const [engine, prefix] of [['oxdna', 'efield'], ['cando', 'cando-efield'], ['snupi', 'snupi-efield'], ['mrdna', 'mrdna-efield'], ['namd', 'md-efield']]) {
    await page.locator(`.engine-selector-btn[data-engine="${engine}"]`).click()
    await page.locator(`#${prefix}-toggle`).click()
    const toggle = page.locator(`#${prefix}-mag-presentation`)
    await toggle.check()
    await expect(overlay).toBeVisible()
    await expect(overlay).toContainText('E-field direction')
    // Oblique direction exposes the extrusion's side walls and front border.
    await page.locator(`#${prefix}-dir-x`).fill('45')
    await page.locator(`#${prefix}-dir-y`).fill('35')
    const row = toggle.locator('xpath=../..')
    await row.getByRole('button', { name: 'E-field direction arrow settings' }).click()
    const dialog = page.getByRole('dialog', { name: 'E-field direction arrow settings' })
    await expect(dialog).toBeVisible()
    await expect(dialog).toHaveClass(/modal--sm/)
    const styles = await dialog.evaluate(el => ({
      font: getComputedStyle(el).fontFamily,
      bodyFont: getComputedStyle(document.body).fontFamily,
      border: getComputedStyle(el).borderTopStyle,
      background: getComputedStyle(el).backgroundColor,
      optionBackground: getComputedStyle(el.querySelector('option')).backgroundColor,
      optionColor: getComputedStyle(el.querySelector('option')).color,
      color: getComputedStyle(el).color,
    }))
    expect(styles.font).toBe(styles.bodyFont)
    expect(styles.border).toBe('solid')
    expect(styles.optionBackground).toBe(styles.background)
    expect(styles.optionColor).toBe(styles.color)
    if (engine === 'oxdna') {
      await page.keyboard.press('Escape')
      await expect(dialog).toBeHidden()
      await expect(row.getByRole('button')).toBeFocused()
      await row.getByRole('button').click()
      const normalSize = page.viewportSize()
      await page.screenshot({ path: testInfo.outputPath('popup-normal.png') })
      await page.setViewportSize({ width: 640, height: 480 })
      const bounds = await dialog.boundingBox()
      expect(bounds.x).toBeGreaterThanOrEqual(0)
      expect(bounds.y).toBeGreaterThanOrEqual(0)
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(640)
      expect(bounds.y + bounds.height).toBeLessThanOrEqual(480)
      await page.screenshot({ path: testInfo.outputPath('popup-constrained.png') })
      // Optional inspection window; screenshots remain inside runner output and
      // are removed by the cleanup reporter on both success and failure.
      if (process.env.NADOC_EFIELD_STYLE_REVIEW) await page.waitForTimeout(45000)
      await page.setViewportSize(normalSize)
      await page.keyboard.press('Escape')
      await expect(dialog).toBeHidden()
      // Narrow layouts automatically close sidebars. Reopen the host after
      // returning to desktop size before continuing the engine checks.
      if (!await page.locator('.engine-selector-btn[data-engine="oxdna"]').isVisible()) {
        await page.locator('[data-tab="dynamics"]').click()
      }
      if (!await toggle.isVisible()) await page.locator(`#${prefix}-toggle`).click()
      await row.getByRole('button').click()
    }
    await dialog.getByLabel('Arrow style').selectOption('thick')
    await dialog.getByLabel('Arrow color', { exact: true }).fill('#ffff00')
    await dialog.getByLabel('Outline color').fill('#ff0000')
    await expect.poll(() => overlay.locator('polygon').count()).toBeGreaterThan(1)
    await expect.poll(() => overlay.locator('polygon').count()).toBeLessThan(9)
    if (engine === 'oxdna' && process.env.NADOC_EFIELD_BORDER_REVIEW) {
      await dialog.getByRole('button', { name: 'Done' }).click()
      await page.screenshot({ path: testInfo.outputPath('thick-arrow-borders.png') })
      await page.waitForTimeout(45000)
      await row.getByRole('button').click()
    }
    await expect(overlay.locator('polygon').first()).toHaveAttribute('stroke', '#ff0000')
    await dialog.getByLabel('Arrow style').selectOption('flat')
    await expect(overlay.locator('polygon')).toHaveCount(1)
    await expect(overlay.locator('polygon')).toHaveAttribute('fill', '#ffff00')
    await dialog.getByRole('button', { name: 'Done' }).click()
    await page.locator(`#${prefix}-toggle`).click()
    await expect(overlay).toBeVisible()
    const bounds = await overlay.boundingBox()
    const viewport = await page.locator('#canvas').boundingBox()
    expect(viewport.x + viewport.width - bounds.x - bounds.width).toBeCloseTo(24, 0)
    expect(bounds.y).toBeLessThan(viewport.y + 70)
    await page.locator(`#${prefix}-toggle`).click()
    await toggle.uncheck()
    await expect(overlay).toBeHidden()
  }
})
