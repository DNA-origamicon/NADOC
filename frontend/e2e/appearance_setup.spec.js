import { test, expect } from '@playwright/test'

// Read-only cube_pore input; no saved designs, jobs or downloads. Browser storage
// is context-local. The isolated config disables session persistence, and its
// teardown cleans playback scratch, bridge credentials and Playwright reports.
for (const supported of [true, false]) {
  test(`Appearance can be configured before activation (OptiX supported: ${supported})`, async ({ page }) => {
    test.setTimeout(180000)
    const errors = []; page.on('pageerror', e => errors.push(e.message))
    let probes = 0
    await page.route('**/api/render/optix/capabilities?verify=true', r => { probes++; return r.fulfill({ json: { installed: true, gpu_verified: supported } }) })
    await page.goto('/?doc=__e2e__appearance-setup&open=cube_pore.nadoc')
    await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/, { timeout: 60000 })
    // Boot hides Welcome before loading; wait until navigation is unlocked.
    await page.waitForFunction(() => window.__nadocTest?.store.getState().currentDesign)
    await expect(page.locator('#file-load-progress')).toBeHidden()
    await expect(page.locator('#left-panel')).not.toHaveClass(/locked-hidden/)
    await page.getByRole('button', { name: 'Close Feature log sidebar', exact: true }).click()
    await page.locator('#photo-tab-btn').click()
    await page.locator('#photo-advanced > summary').click()
    await expect(page.locator('#photo-lighting-enabled')).not.toBeChecked()
    await expect(page.locator('#photo-path-samples')).toBeEnabled()
    expect(probes).toBe(0)
    await expect(page.locator('#photo-trace-preview-backend')).toHaveValue('webgl')
    await page.locator('#photo-path-tracing').check()
    await expect(page.locator('#photo-trace-spinner')).toBeHidden()
    await expect(page.locator('#photo-trace-progress')).toBeHidden()
    expect(probes).toBe(0)
    await page.locator('#photo-path-tracing').uncheck()
    await page.locator('#photo-path-samples').fill('32')
    await page.locator('#photo-path-samples').press('Tab')
    expect(await page.evaluate(() => window.__photoMode.getSettings().pathTraceSamples)).toBe(32)
    expect(await page.evaluate(() => window.__photoMode.isActive())).toBe(false)
    // Deliberately activate before the 250ms profile debounce can save this edit.
    await page.evaluate(() => {
      const input = document.getElementById('photo-key-intensity')
      input.value = '1.35'; input.dispatchEvent(new Event('input', { bubbles: true }))
      document.getElementById('photo-lighting-enabled').click()
    })
    await expect.poll(() => page.evaluate(() => window.__photoMode.isActive())).toBe(true)
    expect(await page.evaluate(() => window.__photoMode.getSettings().keyIntensity)).toBe(1.35)
    await expect.poll(() => probes).toBe(1)
    await expect(page.locator('#photo-trace-preview-backend')).toHaveValue(supported ? 'optix' : 'webgl')
    await expect(page.locator('#photo-trace-backend')).toHaveValue(supported ? 'optix' : 'webgl')
    await page.locator('#photo-lighting-enabled').uncheck()
    await expect(page.locator('#photo-path-samples')).toBeEnabled()
    await expect(page.locator('#photo-trace-spinner')).toBeHidden()
    await expect(page.locator('#photo-trace-progress')).toBeHidden()
    await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem('nadoc.photoProfiles.v1')).Default.keyIntensity)).toBe(1.35)
    expect(errors).toEqual([])
  })
}
