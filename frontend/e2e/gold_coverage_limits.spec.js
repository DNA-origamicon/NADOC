import { expect, test } from '@playwright/test'
import { loadScaffoldedPart } from './helpers/scene_harness.js'

// Only __e2e__gold-coverage.nadoc and its revision store can persist.
// Global teardown removes these on failure as well; no custom screenshots/files.
test('manager applies 32 attached strands and preserves full 100 nm coverage', async ({ page }) => {
  test.setTimeout(180000)
  await loadScaffoldedPart(page, { doc: '__e2e__gold-coverage', name: 'gold-coverage' })
  const id = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const t = window.__nadocTest
    const helix = t.store.getState().currentDesign.helices[0]
    await api.addStrand({ domains: [{ helix_id: helix.id, start_bp: 99, end_bp: 90, direction: 'REVERSE' }] })
    await api.extrudeOverhang({ helixId: helix.id, bpIndex: 90, direction: 'REVERSE',
      isFivePrime: false, neighborRow: 0, neighborCol: 1, lengthBp: 12 })
    await api.assignScaffoldSequence('M13mp18')
    const { patchOverhang } = await import('/src/api/overhang_endpoints.js')
    await patchOverhang(t.store.getState().currentDesign.overhangs[0].id, { sequence: 'ACGTACGTACGT' })
    const id = (await t.nanoparticles.create(20)).nanoparticle_id
    await t.nanoparticles.conjugation.open(id)
    return id
  })
  await page.locator('#np-conj-overhangs .ohc-list-row').first().click()
  await page.locator('#np-conj-create-handle').click()
  await page.locator('#np-conj-count').fill('32')
  await page.locator('#np-conj-apply').click()
  await expect(page.locator('#nanoparticle-conjugate-overlay')).toHaveCount(0, { timeout: 90000 })
  const result = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  expect(result.nanoparticle_conjugations[0].surface_strands).toHaveLength(32)
  expect(result.nanoparticle_connection_versions[0].residual_nm).toBeLessThan(.02)
  expect(result.feature_log.at(-1).op_kind).toBe('nanoparticle-attach-overhang')

  // Use a second particle to check the manager's exact full-coverage count.
  await page.evaluate(async () => {
    const t = window.__nadocTest
    const id = (await t.nanoparticles.create(100)).nanoparticle_id
    await t.nanoparticles.conjugation.open(id)
  })
  await page.locator('#np-conj-sequence').fill('ACGTACGTACGT')
  await page.locator('#np-conj-create-handle').click()
  await page.locator('#np-conj-density').fill('8')
  await expect(page.locator('#np-conj-count')).toHaveValue('3142')
  await expect(page.locator('#np-conj-preview-census')).toContainText('128 representative strands')
  await page.locator('#np-conj-apply').click()
  await expect(page.locator('#nanoparticle-conjugate-overlay')).toHaveCount(0, { timeout: 90000 })
  expect(await page.evaluate(() => window.__nadocTest.store.getState().currentDesign.nanoparticle_conjugations.at(-1).surface_strands.length)).toBe(3142)
})

test('attachment progress uses the centered NADOC dialog layout', async ({ page }) => {
  await page.goto('/?doc=__e2e__gold-progress')
  await page.evaluate(async () => {
    const { showAssetOperationProgress } = await import('/src/ui/asset_operation_progress.js')
    window.__coverageProgress = showAssetOperationProgress({ title: 'Fit nanoparticle attachment', cancel() {} })
    window.__coverageProgress.update('Fitting gold corona…')
  })
  try {
    const dialog = page.getByRole('dialog', { name: 'Fit nanoparticle attachment' })
    await expect(dialog.locator('.modal__header')).toHaveText('Fit nanoparticle attachment')
    await expect(dialog.locator('.modal__body')).toHaveText('Fitting gold corona…')
    await expect(dialog.locator('.modal__actions button').first()).toHaveText('Cancel')
    await expect.poll(async () => {
      const box = await dialog.boundingBox(), viewport = page.viewportSize()
      return Math.abs(box.x + box.width / 2 - viewport.width / 2)
    }).toBeLessThan(2)
    await expect.poll(async () => {
      const box = await dialog.boundingBox(), viewport = page.viewportSize()
      return Math.abs(box.y + box.height / 2 - viewport.height / 2)
    }).toBeLessThan(2)
  } finally {
    await page.evaluate(() => window.__coverageProgress.close())
  }
})
