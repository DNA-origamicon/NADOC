import { test, expect } from '@playwright/test'

// Metadata-only startup exercise; creates and saves no design.
test('shortcut before the welcome module arrives is replayed once', async ({ page }) => {
  let release, requested
  const held = new Promise(resolve => { release = resolve })
  const seen = new Promise(resolve => { requested = resolve })
  await page.route('**/src/app/welcome_startup.js', async route => {
    requested(); await held; await route.continue()
  })
  try {
    await page.goto('/', { waitUntil: 'commit' })
    await seen
    await page.keyboard.press('Control+k')
    release()
    await expect(page.locator('#cmd-palette-overlay')).toBeVisible({ timeout: 20000 })
    await expect(page.locator('#cmd-input')).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(page.locator('#cmd-palette-overlay')).not.toBeVisible()
  } finally { release() }
})
