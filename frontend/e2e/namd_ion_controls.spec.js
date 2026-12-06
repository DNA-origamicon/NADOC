import { test, expect } from '@playwright/test'
import { existsSync, readFileSync } from 'node:fs'

// Read-only existing design/job. Ion requests are intercepted before any analysis
// cache can be written. Session persistence is disabled by the validation config;
// only configured Playwright output and its teardown-managed bridge key persist.
test('saved cube pore job activates ion paths and vector controls', async ({ page }) => {
  test.skip(!existsSync(new URL('../../workspace/cube_pore.nadoc', import.meta.url)))
  test.skip(!existsSync(new URL('../../workspace/md_jobs/796c568b5690/job.json', import.meta.url)))
  test.setTimeout(150000)
  const errors = []
  page.on('pageerror', error => { errors.push(error.message); console.log('PAGE ERROR', error.message) })
  const payload = process.env.NADOC_ION_PAYLOAD && readFileSync(process.env.NADOC_ION_PAYLOAD)
  let release
  const responseGate = new Promise(resolve => { release = resolve })
  let requests = 0
  await page.route('**/api/md/jobs/*/ion-paths?*', async route => {
    requests++
    await responseGate
    if (payload) return route.fulfill({ contentType: 'application/octet-stream', body: payload })
    return route.fulfill({ status: 503, json: { detail: 'Ion control regression: intercepted request' } })
  })
  await page.route('**/api/md/jobs/*/ion-paths-progress?*', route => route.fulfill({ json: {
    state: 'running', stages: [{ stage: 'backfill', done: 64, total: 1046 }],
  } }))
  await page.goto('/?doc=__e2e__namd-ion-controls&open=cube_pore.nadoc')
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/, { timeout: 60000 })
  await page.waitForFunction(() => window.__nadocTest?.store.getState().currentDesign)
  await expect(page.locator('#file-load-progress')).toBeHidden()
  await expect(page.locator('#left-panel')).not.toHaveClass(/locked-hidden/)
  await page.getByRole('button', { name: 'Close Feature log sidebar', exact: true }).click()
  await page.locator('.left-tab-btn[data-tab="dynamics"]').click()
  await page.locator('.engine-selector-btn[data-engine="namd"]').click()
  await page.evaluate(() => window.__nadocMdPanel.selectJob('796c568b5690'))
  const paths = page.locator('#md-ion-paths-toggle')
  await expect(paths).toBeEnabled()
  await paths.check()
  await expect(page.locator('#md-ion-paths-status')).toContainText('64 / 1,046')
  const vector = page.locator('#md-ion-vector-field-toggle')
  await vector.check()
  await expect(page.locator('#md-ion-paths-vector-options')).toBeVisible()
  release()
  await expect(page.locator('#md-ion-paths-status')).toContainText(payload ? '100%' : 'intercepted request', { timeout: 60000 })
  expect(requests).toBe(1)
  await expect(vector).toBeChecked()
  await expect(page.locator('#md-ion-paths-options')).toBeVisible()
  await paths.check()
  await expect.poll(() => requests).toBe(payload ? 1 : 2)
  await expect(page.locator('#md-ion-paths-path-options')).toBeVisible()
  if (payload) {
    await expect(page.locator('#md-ion-paths-status')).toContainText('1,305 aperture crossings')
    await expect.poll(() => page.evaluate(() => {
      const line = window.__nadocScene.getObjectByName('ionPaths-NA')
      return !!line?.visible && line.geometry.instanceCount > 0
    })).toBe(true)
    await page.evaluate(() => window.__photoMode.activate())
    await expect.poll(() => page.evaluate(() => {
      const line = window.__nadocScene.getObjectByName('ionPaths-NA')
      return !!line?.visible && line.material.isLineMaterial && line.geometry.instanceCount > 0
    })).toBe(true)
    await page.evaluate(() => window.__photoMode.deactivate())
  }
  expect(errors).toEqual([])
})
