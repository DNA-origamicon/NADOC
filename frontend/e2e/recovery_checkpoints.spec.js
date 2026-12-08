import { test, expect } from '@playwright/test'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'

test.skip(process.env.NADOC_RECOVERY_CACHE_BYTES !== '0', 'Run with the disposable recovery cache disabled')

test('native history navigates with no recovery cache and the client preserves eviction', async ({ page }) => {
  test.setTimeout(60_000)
  const errors = trackConsoleErrors(page)
  await loadScaffoldedPart(page, { doc: '__e2e__recovery-checkpoints', name: 'recovery-checkpoints' })
  const result = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    await api.createBundle({ cells: [[0, 0]], lengthBp: 32, name: '__e2e__recovery-checkpoints' })
    const original = store.getState().currentDesign
    const ids = original.helices.map(h => h.id)
    const row = original.feature_log[0]
    await api.seekFeatures(-2)
    const empty = store.getState().currentDesign.helices.length
    await api.seekFeatures(-1)
    await api.getDesign()
    const restored = store.getState().currentDesign
    return { empty, ids, restored: restored.helices.map(h => h.id),
      evicted: row.evicted, payload: row.post_state_gz_b64,
      finalEvicted: restored.feature_log[0].evicted,
      finalPayload: restored.feature_log[0].post_state_gz_b64 }
  })
  expect(result.empty).toBe(0)
  expect(result.restored).toEqual(result.ids)
  expect(result.evicted).toBe(true)
  expect(result.finalEvicted).toBe(true)
  expect(result.payload || '').toBe('')
  expect(result.finalPayload || '').toBe('')
  await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
  expect(errors).toEqual([])
})
