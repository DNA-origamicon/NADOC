import { test, expect } from '@playwright/test'

// Metadata-only fixtures: no design opens, authoring, or workspace writes.
test('delayed file and size responses do not expose shifting click targets', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  let releaseFiles, releaseSizes
  const filesReady = new Promise(resolve => { releaseFiles = resolve })
  const sizesReady = new Promise(resolve => { releaseSizes = resolve })
  await page.addInitScript(() => localStorage.setItem('nadoc:library-files:v1', JSON.stringify([
    { path: 'cached.nadoc', name: 'Cached', type: 'part', size_bytes: 10 },
  ])))
  await page.route('**/api/library/files', async route => {
    await filesReady
    await route.fulfill({ json: [
      { path: 'a.nadoc', name: 'A', type: 'part', size_bytes: 100 },
      { path: 'b.nadoc', name: 'B', type: 'part', size_bytes: 200 },
    ] })
  })
  await page.route('**/api/library/disk-usage', async route => {
    await sizesReady
    await route.fulfill({ json: { 'a.nadoc': 1024 ** 3 } })
  })
  await page.route('**/api/collaboration/peers/status', route => route.fulfill({ json: { peers: [] } }))
  try {
    await page.goto('/')
    await expect(page.locator('.lib-loading')).toBeVisible()
    await expect(page.locator('.lib-file-row')).toHaveCount(0)
    releaseFiles()
    await expect(page.locator('.lib-file-row')).toHaveCount(2)
    await page.locator('.lib-sort-col', { hasText: /^Size$/ }).click()
    const target = page.locator('[data-library-path="b.nadoc"]')
    await target.focus()
    await target.hover()
    const before = await target.boundingBox()
    await target.evaluate(row => { window.__stableLibraryRow = row })
    releaseSizes()
    await expect(page.locator('[data-library-path="a.nadoc"] .lib-row-size')).toContainText('GB')
    expect(await target.boundingBox()).toEqual(before)
    expect(await target.evaluate(row => row === window.__stableLibraryRow)).toBe(true)
    await expect(target).toBeFocused()
    await target.click({ modifiers: ['Control'] })
    await expect(target).toHaveAttribute('aria-selected', 'true')
    expect(errors).toEqual([])
  } finally {
    releaseFiles()
    releaseSizes()
  }
})
