import { expect, test } from '@playwright/test'
import { readFileSync, existsSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'
const require = createRequire(import.meta.url)
const { PNG } = require(join(dirname(require.resolve('playwright-core/package.json')), 'lib/utilsBundle.js'))

// Optional workstation fixture: read only, no saved copy. The runner isolates
// workspace/project/cache writes; autosave is blocked and session caching is off.
const fixture = process.env.NADOC_DIFFERENCE_FIXTURE

for (const mode of ['multi-view', 'multi-overlay']) test(`${mode}: G-clef threshold removes sweep ripples without rebuilding comparison geometry`, async ({ page }) => {
  test.skip(!fixture || !existsSync(fixture), 'Set NADOC_DIFFERENCE_FIXTURE to the local G-clef design')
  test.setTimeout(240_000)
  const content = readFileSync(fixture, 'utf8')
  const digest = createHash('sha256').update(content).digest('hex')
  const errors = []; let previews = 0
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
  page.on('response', response => { if (response.url().endsWith('/multi-view/preview')) console.log(`G-clef preview response: ${response.status()}`) })
  page.on('request', request => { if (request.url().endsWith('/multi-view/preview')) previews++ })
  await page.route('**/api/design/save-workspace', route => route.fulfill({ status: 200, json: { saved: true } }))
  await page.goto('/?doc=__e2e__difference-filter')
  await page.waitForFunction(() => !!window.__nadocTest?.setRepresentation)
  await page.evaluate(async content => {
    const api = await import('/src/api/client.js')
    await window.__nadocTest.setRepresentation('hull-prism')
    await api.importDesign(content)
    document.getElementById('welcome-screen')?.classList.add('hidden')
    document.getElementById('right-tab-strip')?.classList.remove('locked-inactive')
    document.getElementById('right-panel')?.classList.remove('locked-inactive', 'hidden')
  }, content)
  await page.locator('.right-tab-btn[data-tab="visualization"]').click()
  const loadouts = JSON.parse(content).loadouts
  const started = Date.now()
  await page.evaluate(async ({ ids, mode }) => window.__nadocTest[mode === 'multi-view' ? 'configureMultiView' : 'configureMultiOverlay']({ count: 2, representations: ['hull-prism', 'hull-prism'], sources: ids.map(loadoutId => ({ loadoutId })) }), { ids: loadouts.slice(0, 2).map(l => l.id), mode })
  console.log(`G-clef preview panes loaded in ${Date.now() - started} ms`)
  await page.locator(mode === 'multi-view' ? '.mv-highlight-differences' : '.mo-highlight-differences').check()
  const host = page.locator(`#right-${mode}-body`)
  const slider = host.locator('.mv-difference-limit'), spinner = host.locator('.mv-difference-spinner'), status = host.locator('.mv-difference-status')
  await expect(slider).toBeVisible()
  await expect(spinner).toBeVisible()
  await expect(status).toContainText('Showing displacement', { timeout: 180_000 })
  const moved = async () => Number((await status.textContent()).match(/: (\d+) moved/)[1])
  const magentaPixels = async () => {
    const { data } = PNG.sync.read(await page.locator('#canvas').screenshot())
    let count = 0
    for (let i = 0; i < data.length; i += 4) if (data[i] > 180 && data[i + 2] > 140 && data[i + 1] < 140) count++
    return count
  }
  const beforePixels = await magentaPixels()
  const all = await moved(), initialMs = Date.now() - started, requests = previews
  expect(all).toBeGreaterThan(0)
  const maximum = Number(await slider.getAttribute('max'))
  const threshold = Math.max(.002, Math.round(maximum * .5 * 1000) / 1000)
  const updateStarted = Date.now()
  // Rapid inputs supersede older calculations, using only the latest threshold.
  await slider.evaluate((input, limit) => {
    for (const value of [limit / 4, limit / 2, limit]) {
      input.value = String(value); input.dispatchEvent(new Event('input', { bubbles: true }))
    }
  }, threshold)
  await expect(spinner).toBeVisible()
  await expect(status).toContainText(`Showing displacement > ${threshold.toFixed(3)} nm`, { timeout: 15_000 })
  await expect(spinner).toBeHidden()
  const filtered = await moved()
  expect(filtered).toBeLessThan(all); expect(filtered).toBeGreaterThan(0)
  const filterMs = Date.now() - updateStarted
  const afterPixels = await magentaPixels()
  expect(afterPixels).toBeLessThan(beforePixels)
  expect(previews).toBe(requests)
  console.log(JSON.stringify({ fixture: 'G-clef', initialMs, filterMs, beforePixels, afterPixels, allSites: all, filteredSites: filtered, thresholdNm: threshold, maxDisplacementNm: maximum, additionalPreviewRequests: previews - requests }))
  await page.locator(mode === 'multi-view' ? '.mv-highlight-differences' : '.mo-highlight-differences').uncheck()
  await expect(slider).toHaveCount(0); await expect(spinner).toHaveCount(0)
  expect(createHash('sha256').update(readFileSync(fixture)).digest('hex')).toBe(digest)
  expect(errors).toEqual([])
})
