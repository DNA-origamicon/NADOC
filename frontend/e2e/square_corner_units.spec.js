import { readFileSync, readdirSync } from 'node:fs'
import { test, expect } from '@playwright/test'

// All writes are owned by the isolated launcher and removed in its finally.
// Source parts are read-only; saved test documents have the __e2e__ prefix.
const folder = new URL('../../workspace/Shared Designs/Corner Studies/', import.meta.url)
for (const file of readdirSync(folder).filter(name => name.endsWith('.nadoc'))) {
  test(`Square Corner opens with native process: ${file}`, async ({ page }, testInfo) => {
    test.setTimeout(180000)
    const original = readFileSync(new URL(file, folder), 'utf8')
    const doc = '__e2e__square-corner-units'
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    await page.setViewportSize({ width: 1600, height: 1000 })
    await page.goto(`/?doc=${doc}`)
    await page.waitForFunction(() => !!window.__nadocTest?.store)
    await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
    await page.locator('#menu-file-new').click()
    await page.locator('#new-design-name').fill(doc)
    await page.getByRole('button', { name: 'Create', exact: true }).click()
    const operations = await page.evaluate(async ({ original, doc }) => {
      const api = await import('/src/api/client.js')
      const hold = api.holdFeatureEditSaves()
      await hold.ready
      try {
        if (!await api.importDesign(original)) throw new Error('Native import failed')
        await api._syncFromDesignResponse(await api._request('PUT', '/design/metadata', { name: doc }), { skipGeometry: true })
        const full = await api._request('GET', '/design/feature-log/full')
        return full.feature_log.map(f => f.op_kind || f.feature_type)
      } finally { hold.release() }
    }, { original, doc })
    expect(operations.slice(0, 3)).toEqual(['bundle-create', 'cluster_create', 'corner'])
    await page.waitForFunction(() => window.__nadocTest.store.getState().currentGeometry?.length > 6000)
    await page.evaluate(async () => {
      window.__nadocTest.setRepresentation('full')
      const THREE = await import('/node_modules/three/build/three.module.js')
      const box = new THREE.Box3()
      for (const n of window.__nadocTest.store.getState().currentGeometry) box.expandByPoint(new THREE.Vector3(...n.backbone_position))
      const center = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3()).length()
      window.__nadocTest.applyCameraPoseForTest({ target: center.toArray(), position: center.clone().add(new THREE.Vector3(size*.7, size*1.4, size*.8)).toArray() })
    })
    await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
    await expect(page.locator('#sync-status-text')).toContainText('saved', { timeout: 60000 })
    await page.screenshot({ path: testInfo.outputPath('native-square.png') })
    console.log('Native square inspection:', testInfo.outputPath('native-square.png'))
    if (process.env.NADOC_REVIEW_INSPECTION_MS) await page.waitForTimeout(Math.min(60000, Number(process.env.NADOC_REVIEW_INSPECTION_MS)))
    expect(errors).toEqual([])
  })
}
