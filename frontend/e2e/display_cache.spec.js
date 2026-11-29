import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'
import { trackConsoleErrors } from './helpers/scene_harness.js'

// Only the isolated history launcher runs this spec. Its finally removes the
// workspace, project revisions, cache DB, browser profile and test output.
test('Corner reopen uses persisted display and preserves visible geometry', async ({ page }, testInfo) => {
  test.setTimeout(180_000)
  const original = readFileSync(fileURLToPath(new URL('../../workspace/corner_test.nadoc', import.meta.url)), 'utf8')
  const doc = '__e2e__display-cache'
  const errors = trackConsoleErrors(page)
  const cacheStates = []
  page.on('response', response => {
    if (response.url().endsWith('/design/geometry')) cacheStates.push(response.headers()['x-nadoc-display-cache'])
  })
  await page.goto(`/?doc=${doc}`)
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill(doc)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  const run = async () => page.evaluate(async ({ original, doc }) => {
    const api = await import('/src/api/client.js')
    const hold = api.holdFeatureEditSaves()
    await hold.ready
    const started = performance.now()
    try {
      if (!await api.importDesign(original)) throw new Error('Import failed')
      const elapsed = performance.now() - started
      await api._syncFromDesignResponse(await api._request('PUT', '/design/metadata', { name: doc }), { skipGeometry: true })
      const state = window.__nadocTest.store.getState()
      return { elapsed, geometry: JSON.stringify(state.currentGeometry), axes: JSON.stringify(state.currentHelixAxes) }
    } finally { hold.release() }
  }, { original, doc })
  const first = await run()
  await expect(page.locator('#sync-status-text')).toContainText('saved', { timeout: 60_000 })
  const second = await run()
  expect(cacheStates).toContain('stored')
  expect(cacheStates.at(-1)).toBe('hit')
  expect(second.geometry).toBe(first.geometry)
  expect(second.axes).toBe(first.axes)
  console.log(JSON.stringify({ firstOpenMs: first.elapsed, cachedOpenMs: second.elapsed, cacheStates }))
  await page.evaluate(async () => {
    window.__nadocTest.setRepresentation('full')
    const THREE = await import('/node_modules/three/build/three.module.js')
    const box = new THREE.Box3()
    for (const n of window.__nadocTest.store.getState().currentGeometry) box.expandByPoint(new THREE.Vector3(...n.backbone_position))
    const center = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3()).length()
    window.__nadocTest.applyCameraPoseForTest({ target: center.toArray(), position: center.clone().add(new THREE.Vector3(size * .7, size * 1.4, size * .8)).toArray() })
  })
  await page.screenshot({ path: testInfo.outputPath('cached-corner.png') })
  expect(errors).toEqual([])
})
