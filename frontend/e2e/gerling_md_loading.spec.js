/** Read-only actual-job regression. No authoring, job writes, or session saves.
 * Config disables session persistence; global teardown removes __e2e__ caches.
 */
import { test, expect } from '@playwright/test'
import { rm } from 'node:fs/promises'

// The default config puts playback tables under the checkout even when the
// actual job workspace is external. Its global teardown follows that external
// workspace, so explicitly clean the checkout's rebuildable test cache too.
test.afterAll(async () => {
  await rm(new URL('../../workspace/playwright_tests/__e2e__md-playback', import.meta.url), { recursive: true, force: true })
})

test.afterEach(async ({ page }) => {
  console.log('FINAL_STATE', await page.evaluate(() => ({
    trajectory: document.getElementById('md-jobs-traj-status')?.textContent,
    display: document.getElementById('md-jobs-display-status')?.textContent,
    states: window.__gerlingMdStates,
  })).catch(() => null))
})

test('Gerling extra-T relaxation loads trajectory and Display MD', async ({ page }) => {
  test.setTimeout(300_000)
  const job = await page.request.get('/api/md/jobs/3ec95fb07c6b')
  test.skip(job.status() === 404, 'Preserved Gerling extra-T relaxation is unavailable')
  expect(job.ok()).toBe(true)
  const errors = []
  page.on('pageerror', e => { errors.push(e.message); console.log('PAGE_ERROR', e.message) })
  page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE_ERROR', m.text()) })
  await page.goto('/?doc=__e2e__gerling_md_loading')
  await page.waitForFunction(() => !!window.__nadocTest)
  const welcome = page.locator('#welcome-screen')
  await welcome.locator('.lib-row-name', { hasText: /^Gerling2018_FigS1_p7560_LOOP_OVERHANGS_WITH_EXTRA_T$/ }).first().click()
  await expect(welcome).toHaveClass(/hidden/, { timeout: 90_000 })
  await page.locator('.left-tab-btn[data-tab="dynamics"]').click()
  await page.locator('.engine-selector-btn[data-engine="namd"]').click()
  const row = page.locator('#simulate-jobs-list [data-job-id="3ec95fb07c6b"]')
  await row.waitFor({ state: 'attached', timeout: 90_000 })
  await row.evaluate(el => el.click())
  await expect(page.locator('#md-jobs-traj-toggle')).toBeEnabled({ timeout: 30_000 })
  await page.locator('#md-jobs-traj-toggle').check({ force: true })
  await expect(page.locator('#md-jobs-traj-status')).toContainText(/\d+ frames ·/, { timeout: 100_000 })
  console.log('TRAJECTORY', await page.locator('#md-jobs-traj-status').textContent())
  await page.evaluate(() => {
    window.__gerlingMdStates = []
    window.addEventListener('nadoc:md-display-state', e => {
      window.__gerlingMdStates.push(e.detail)
      console.log('MD_STATE', JSON.stringify(e.detail))
    })
  })
  await page.locator('#md-jobs-display-toggle').check({ force: true })
  await expect.poll(() => page.evaluate(() => window.__gerlingMdStates.some(s => s.state === 'frame')), { timeout: 150_000 }).toBe(true)
  expect(errors).toEqual([])
})
