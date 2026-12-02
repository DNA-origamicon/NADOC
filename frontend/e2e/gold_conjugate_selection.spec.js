import { expect, test } from '@playwright/test'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'

// Native authoring creates only __e2e__gold-selection and its revision store.
// Configured global teardown removes both, including after failure. No custom artifacts.
test('overhang toggles preserve coverage and deselection applies a standalone corona', async ({ page }) => {
  test.setTimeout(90000)
  const errors = trackConsoleErrors(page)
  await loadScaffoldedPart(page, { doc: '__e2e__gold-selection', name: 'gold-selection' })
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { patchOverhang } = await import('/src/api/overhang_endpoints.js')
    const t = window.__nadocTest
    const first = t.store.getState().currentDesign.helices[0]
    const added = await api._request('POST', '/design/helix-at-cell', { row: 2, col: 0, length_bp: 200 })
    await api._syncFromDesignResponse(added)
    const second = t.store.getState().currentDesign.helices.find(h => h.grid_pos?.[0] === 2 && h.grid_pos?.[1] === 0)
    for (const [helix, row] of [[first, 0], [second, 2]]) {
      await api.addStrand({ domains: [{ helix_id: helix.id, start_bp: 99, end_bp: 90, direction: 'REVERSE' }] })
      await api.extrudeOverhang({ helixId: helix.id, bpIndex: 90, direction: 'REVERSE',
        isFivePrime: false, neighborRow: row, neighborCol: 1, lengthBp: 12 })
    }
    await api.assignScaffoldSequence('M13mp18')
    const overhangs = t.store.getState().currentDesign.overhangs
    if (overhangs.length !== 2) throw new Error(`Expected two authored overhangs; got ${overhangs.length}`)
    await patchOverhang(overhangs[0].id, { sequence: 'AAAAAAAAAAAA' })
    await patchOverhang(overhangs[1].id, { sequence: 'CCCCCCCCCCCC' })
    const id = (await t.nanoparticles.create(20)).nanoparticle_id
    await t.nanoparticles.conjugation.open(id)
  })
  const rows = page.locator('#np-conj-overhangs .ohc-list-row')
  const slider = page.locator('#np-conj-density'), count = page.locator('#np-conj-count')
  const sequence = page.locator('#np-conj-sequence'), apply = page.locator('#np-conj-apply')
  await slider.fill('7')
  const chosen = await count.inputValue()
  for (const index of [0, 1]) {
    await rows.nth(index).click()
    await expect(slider).toHaveValue('7')
    await expect(count).toHaveValue(chosen)
    await expect(rows.nth(index)).toHaveClass(/is-selected/)
    await expect(sequence).toHaveValue(index === 0 ? 'TTTTTTTTTTTT' : 'GGGGGGGGGGGG')
    await expect(apply).toBeDisabled()
    await page.locator('#np-conj-create-handle').click()
    await expect(apply).toBeEnabled()
  }
  await count.fill('32')
  const manualStep = await slider.inputValue()
  await rows.nth(0).click()
  await expect(count).toHaveValue('32')
  await expect(slider).toHaveValue(manualStep)
  await page.locator('#np-conj-create-handle').click()
  await rows.nth(0).click()
  await expect(page.locator('#np-conj-overhangs .is-selected')).toHaveCount(0)
  await expect(sequence).toHaveValue('TTTTTTTTTTTT')
  await expect(count).toHaveValue('32')
  await expect(slider).toHaveValue(manualStep)
  await expect(apply).toBeDisabled()
  await expect(page.locator('#np-conj-status')).toContainText('Standalone handle')
  await page.locator('#np-conj-create-handle').click()
  await apply.click()
  await expect(page.locator('#nanoparticle-conjugate-overlay')).toHaveCount(0, { timeout: 30000 })
  const design = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  expect(design.nanoparticle_conjugations[0].surface_strands).toHaveLength(32)
  expect(design.nanoparticle_connection_versions ?? []).toHaveLength(0)
  expect(errors).toEqual([])
})
