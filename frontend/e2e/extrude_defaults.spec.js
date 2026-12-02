import { test, expect } from '@playwright/test'

// Only empty __e2e__ parts are saved; global-teardown removes their files and
// revision stores on success/failure. Draft selections never commit geometry.
for (const [lattice, bp] of [['HONEYCOMB', 42], ['SQUARE', 64]]) {
  test(`${lattice} extrusion starts at ${bp} bp and scaffold chips fit the preview`, async ({ page }) => {
    await page.goto(`/?doc=__e2e__extrude-default-${lattice}`)
    await expect(page.locator('#canvas')).toBeVisible()
    await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
    await page.click('#menu-file-new')
    await page.fill('#new-design-name', `__e2e__Extrude default ${lattice}`)
    await page.check(`input[name="new-lattice-type"][value="${lattice}"]`)
    await page.getByRole('button', { name: 'Create', exact: true }).click()
    await expect(page.locator('#welcome-screen')).not.toBeVisible()
    await page.locator('.menu-item').filter({ hasText: 'Tools' }).first().hover()
    await page.click('#menu-tools-extrude')
    await expect.poll(() => page.locator('#slice-length').inputValue()).toBe(String(bp))
    await expect.poll(() => page.evaluate(() => window.__nadocTest.getSliceCellScreenPositions().length)).toBeGreaterThan(0)
    await page.waitForTimeout(650) // let the source-plane camera transition settle
    const cell = await page.evaluate(() => window.__nadocTest.getSliceCellScreenPositions().find(c => c.row === 0 && c.col === 0))
    await page.mouse.click(cell.x, cell.y)
    await page.click('#extrude-next')
    await page.waitForTimeout(650)
    const distance = () => page.evaluate(() => {
      const { camera, controls } = window.__nadocTest
      return camera.position.distanceTo(controls.target)
    })
    const before = await distance()
    const chip = page.locator('#slice-scaffold-rec .rec-chip').first()
    const recommended = await chip.getAttribute('data-bp')
    await chip.click()
    await expect(page.locator('#slice-length')).toHaveValue(recommended)
    await expect.poll(distance).toBeGreaterThan(before * 2)
    await page.click('#slice-cancel-btn')
    await page.click('#extrude-next')
    await expect(page.locator('#slice-length')).toHaveValue(recommended)
  })
}
