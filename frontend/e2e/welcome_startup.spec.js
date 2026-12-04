import { test, expect } from '@playwright/test'

// Read-only startup measurement with the real workspace listing. No designs open.
test('welcome startup timing', async ({ page }) => {
  const errors = []
  let listingRequests = 0
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => { if (new URL(request.url()).pathname === '/api/library/files') listingRequests++ })
  await page.addInitScript(() => {
    performance.setResourceTimingBufferSize(5000)
    new MutationObserver(() => {
      if (!window.__welcomeFilesAt && document.querySelector('.lib-file-row, .lib-folder-row')) {
        requestAnimationFrame(() => { window.__welcomeFilesAt ??= performance.now() })
      }
    }).observe(document, { childList: true, subtree: true })
  })
  await page.goto('/', { waitUntil: 'commit' })
  await expect.poll(() => page.evaluate(() => window.__welcomeFilesAt), { timeout: 30000 }).toBeTruthy()
  const timing = await page.evaluate(() => ({
    filesMs: window.__welcomeFilesAt,
    resources: performance.getEntriesByType('resource').length,
    listing: performance.getEntriesByType('resource').filter(r => r.name.includes('/api/library/files')).map(r => ({ start: r.startTime, duration: r.duration })),
  }))
  console.log('WELCOME_STARTUP', timing)
  expect(timing.filesMs).toBeLessThan(2000)
  const row = page.locator('.lib-file-row, .lib-folder-row').first()
  const initialBounds = await row.boundingBox()
  await row.evaluate(element => { window.__startupRow = element })
  // Exercise an editor-owned menu immediately, before the editor graph is ready.
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await expect(page.locator('#new-design-name')).toBeVisible({ timeout: 20000 })
  await page.getByRole('button', { name: 'Cancel', exact: true }).click()
  expect(await page.evaluate(() => window.__startupRow.isConnected)).toBe(true)
  const finalBounds = await row.boundingBox()
  // Sidebar layout can round its horizontal center by half a CSS pixel.
  expect(Math.abs(finalBounds.x - initialBounds.x)).toBeLessThanOrEqual(1)
  for (const key of ['y', 'width', 'height']) expect(finalBounds[key]).toBe(initialBounds[key])
  expect(listingRequests).toBe(1)
  expect(errors).toEqual([])
})
