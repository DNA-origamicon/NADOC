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

// Artifact inventory: mocked workspace metadata and a rejected open only; no
// authored/saved parts, jobs, session designs, downloads or external artifacts.
test('an early file click stays visible and cancellable while its open is pending', async ({ page }) => {
  let releaseEditor, releaseOpen
  const editor = new Promise(resolve => { releaseEditor = resolve })
  const opened = new Promise(resolve => { releaseOpen = resolve })
  let requests = 0
  await page.route('**/src/main.js*', async route => { await editor; await route.continue() })
  await page.route('**/api/library/files', route => route.fulfill({ json: [
    { path: '__e2e__startup.nadoc', name: 'Startup probe', type: 'part', size_bytes: 0 },
  ] }))
  await page.route('**/api/library/open-part', async route => {
    requests++
    await opened
    await route.fulfill({ status: 404, json: { detail: 'Startup probe finished' } })
  })
  try {
    await page.goto('/', { waitUntil: 'commit' })
    const row = page.locator('[data-library-path="__e2e__startup.nadoc"]')
    await row.click()
    await expect(page.locator('#file-load-progress')).toBeVisible()
    await expect(page.locator('#flp-status')).toContainText('Starting editor')
    await expect.poll(() => requests).toBe(1)
    releaseEditor()
    await expect(page.locator('#flp-cancel')).toBeVisible({ timeout: 20000 })
    await page.locator('#flp-cancel').click()
    await expect(page.locator('#flp-status')).toContainText('Cancelling')
    releaseOpen()
    await expect(page.locator('#file-load-progress')).not.toBeVisible({ timeout: 20000 })
    await expect(page.locator('#welcome-screen')).toBeVisible()
    expect(requests).toBe(1)
  } finally { releaseEditor(); releaseOpen() }
})
