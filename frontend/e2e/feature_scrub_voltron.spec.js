import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'

const source = new URL('../../workspace/VoltronCoreArm.nadoc', import.meta.url)
// Read-only diagnosis of an existing legacy file. No copies or authored structures.
// Session cache is disabled by the test config; block workspace saves. Browser
// recovery lives only in Playwright's disposable context. Source bytes are checked
// in afterEach, including after failures. Reports/bridge keys use global cleanup.
const original = readFileSync(source, 'utf8')
test.afterEach(() => expect(readFileSync(source, 'utf8')).toBe(original))

test('VoltronCoreArm scrubber stays at the edge until its feature is visible', async ({ page }) => {
  test.setTimeout(180000)
  await page.route('**/api/design/save-workspace', route => route.abort())
  page.on('pageerror', error => console.log('VOLTRON_PAGE_ERROR', error.message))
  await page.route('**/api/library/open-part', async route => {
    const response = await page.request.post(`${process.env.NADOC_E2E_API_BASE}/api/design/import`, {
      headers: { 'X-NADOC-Doc': route.request().headers()['x-nadoc-doc'] }, data: { content: original },
    })
    console.log('VOLTRON_IMPORT_STATUS', response.status())
    await route.fulfill({ response })
  })
  await page.goto('/?doc=__e2e__scrub-voltron-readonly&open=VoltronCoreArm.nadoc')
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(() => window.__nadocTest.pauseViewerRenderingForTest())
  await page.waitForFunction(() => window.__nadocTest?.store.getState().currentDesign?.feature_log?.length === 94)
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/, { timeout: 60000 })
  if (!await page.locator('#fl-list').isVisible()) await page.locator('#left-tab-toggle').click()
  await expect(page.locator('#fl-list [data-fl-row]').last()).toBeAttached()
  console.log('VOLTRON_LOADED')
  const samples = []
  for (const fraction of [0, 0.2, 0.4, 0.6, 0.8, 1]) {
    await page.evaluate(fraction => {
      const panel = document.querySelector('#fl-list').closest('.sidebar-column-body')
      panel.scrollTop = fraction * (panel.scrollHeight - panel.clientHeight)
    }, fraction)
    await page.waitForTimeout(150)
    samples.push(await page.evaluate(() => {
      const panel = document.querySelector('#fl-list').closest('.sidebar-column-body')
      const thumb = document.querySelector('#fl-rail .feature-seek-readiness').parentElement
      const target = [...document.querySelectorAll('#fl-list [data-fl-row]')].at(-1).getBoundingClientRect()
      const p = panel.getBoundingClientRect(), t = thumb.getBoundingClientRect()
      const rail = document.querySelector('#fl-rail').getBoundingClientRect()
      return { scroll: panel.scrollTop, target: target.top + target.height / 2,
        thumb: t.top + t.height / 2, edge: p.top + panel.clientTop + panel.clientHeight - t.height / 2 - 2,
        railTop: rail.top, railHeight: rail.height, topStyle: thumb.style.top }
    }))
  }
  console.log('VOLTRON_SCRUB_SAMPLES', samples)
  for (const sample of samples) expect(sample.thumb).toBeCloseTo(Math.min(sample.target, sample.edge), 0)
})
