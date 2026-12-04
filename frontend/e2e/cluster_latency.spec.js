import { test, expect } from '@playwright/test'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'

test('2x3 square lattice: two 1x3 clusters and dissolution latency', async ({ page }) => {
  test.setTimeout(90_000)
  const errors = trackConsoleErrors(page)
  await loadScaffoldedPart(page, { doc: '__e2e__cluster-latency', name: 'cluster-latency' })
  const result = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    await api.createBundle({ cells: [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2]],
      lengthBp: 64, latticeType: 'SQUARE', name: '__e2e__cluster-latency' })
    const original = store.getState().currentGeometry
    const helices = store.getState().currentDesign.helices
    const timings = []
    const measure = async (action, fn) => {
      const start = performance.now()
      if (!await fn()) throw new Error(action + ' failed')
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      timings.push({ action, ms: performance.now() - start })
    }
    for (let row = 0; row < 2; row++) {
      const selected = new Set(helices.filter(h => h.grid_pos[0] === row).map(h => h.id))
      const items = store.getState().currentDesign.strands
        .filter(s => s.domains.every(d => selected.has(d.helix_id)))
        .map(s => ({ kind: 'strand', id: s.id }))
      store.setState({ selection: { context: 'design', level: 'strand', items, primary: items[0] } })
      const count = store.getState().currentDesign.feature_log.length
      await measure(`create ${row + 1}`, async () => {
        document.querySelector('#cluster-new-btn').click()
        await new Promise((resolve, reject) => {
          const deadline = performance.now() + 15000
          const check = () => {
            if (store.getState().currentDesign.feature_log.length > count) return resolve()
            if (performance.now() > deadline) return reject(new Error('Creation timed out'))
            requestAnimationFrame(check)
          }
          check()
        })
        return true
      })
    }
    const created = store.getState().currentDesign
    for (const cluster of created.cluster_transforms.filter(c => !c.is_default)) {
      await measure(`dissolve ${cluster.name}`, () => api.deleteCluster(cluster.id))
    }
    return { timings, geometryEqual: JSON.stringify(original) === JSON.stringify(store.getState().currentGeometry) }
  })
  console.log('CLUSTER_LATENCY', JSON.stringify(result))
  expect(result.geometryEqual).toBe(true)
  for (const timing of result.timings) expect(timing.ms, timing.action).toBeLessThan(500)
  await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
  const revert = page.getByTitle('Revert to before this cluster creation (removes this and all later features)').first()
  await expect(revert).toBeVisible()
  await revert.click()
  const reverted = page.waitForResponse(r => r.url().endsWith('/design/features/1/revert') && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Revert', exact: true }).click()
  expect((await reverted).ok()).toBe(true)
  await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.length)).toBe(1)
  await page.evaluate(async () => { const api = await import('/src/api/client.js'); await api.undo() })
  await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.length)).toBe(5)
  expect(errors).toEqual([])
})
