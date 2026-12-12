import { expect, test } from '@playwright/test'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'

// Native authoring creates only __e2e__gold-distal-apply and its revision store.
// Configured global teardown removes both, including after failure. No custom artifacts.
test('Explicit attachment after Conjugate Manager Apply and saved-version reapply use distal placement', async ({ page }, testInfo) => {
  test.setTimeout(300000)
  const errors = trackConsoleErrors(page)
  page.on('pageerror', error => console.log('PAGE_ERROR', error.stack))
  page.on('response', async response => {
    if (response.url().includes('/revert')) console.log('REVERT_RESPONSE', await response.text())
  })
  page.on('dialog', async dialog => { errors.push(dialog.message()); console.log('DIALOG', dialog.message()); await dialog.dismiss() })
  await loadScaffoldedPart(page, { doc: '__e2e__gold-distal-apply', name: 'gold-distal-apply' })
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
  await page.locator('#np-conj-overhangs .ohc-list-row').first().click()
  await page.locator('#np-conj-count').fill('32')
  await page.locator('#np-conj-create-handle').click()
  await page.locator('#np-conj-apply').click()
  await expect(page.locator('#nanoparticle-conjugate-overlay')).toHaveCount(0, { timeout: 180000 })
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const design = window.__nadocTest.store.getState().currentDesign
    if (design.nanoparticle_connection_versions.some(v => v.applied)) throw new Error('Manager unexpectedly attached a strand')
    const owner = design.nanoparticle_conjugations[0]
    if (!await api.attachNanoparticleToOverhang(owner.nanoparticle_id, design.overhangs[0].id,
      { strand_id: owner.surface_strands[0].strand_id })) throw new Error('Explicit attachment failed')
  })
  const design = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  expect(design.nanoparticle_connection_versions.filter(v=>v.applied)).toHaveLength(1)
  expect(design.feature_log.at(-1).op_kind).toBe('nanoparticle-attach-overhang')
  expect(design.nanoparticle_connection_versions[0].residual_nm).toBeLessThan(.02)
  await page.evaluate(()=>{
    const t=window.__nadocTest, p=t.nanoparticles.rendered()[0].position
    t.controls.target.set(...p)
    t.camera.position.set(p[0]+45,p[1]+30,p[2]+55)
    t.controls.update()
  })
  await page.screenshot({path:testInfo.outputPath('distal-applied.png')})
  console.log('DISTAL_SCREENSHOT',testInfo.outputPath('distal-applied.png'))
  // Revert a later feature while retaining a numerical fitting/application prefix.
  await page.evaluate(async () => window.__nadocTest.nanoparticles.create(10))
  const beforeRevert = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  const last = beforeRevert.feature_log.length - 1
  console.log('REVERT_START', await page.evaluate(async () => (await import('/src/api/client.js')).currentRevisionWatermark()))
  await page.locator('[title^="Revert to before "]').last().click()
  await page.getByRole('button', { name: 'Revert', exact: true }).click()
  await expect.poll(async () => { expect(errors).toEqual([]); return page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.length) },
    { timeout: 180000 }).toBe(last)
  const reverted = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  expect(reverted.nanoparticles).toHaveLength(1)
  expect(reverted.nanoparticle_connection_versions.filter(v => v.applied)).toHaveLength(1)
  await page.evaluate(async () => (await import('/src/api/client.js')).undo())
  await expect.poll(async () => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.nanoparticles.length)).toBe(2)
  await page.evaluate(async () => (await import('/src/api/client.js')).redo())
  await expect.poll(async () => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.nanoparticles.length)).toBe(1)
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js'), t=window.__nadocTest
    const d=t.store.getState().currentDesign, p=d.nanoparticles[0].id, v=d.nanoparticle_connection_versions[0].id
    await api.patchNanoparticleConnectionVersion(p,v,{applied:false})
    await api.patchNanoparticleConnectionVersion(p,v,{applied:true})
  })
  const reapplied = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  expect(reapplied.nanoparticle_connection_versions.filter(v=>v.applied)).toHaveLength(1)
  const joint = d => d.nanoparticle_conjugations[0].surface_strands.find(r=>r.bound_overhang_id).backbone_attachment_local_nm
  expect(Math.hypot(...joint(reapplied))).toBeCloseTo(Math.hypot(...joint(design)),5)
  expect(reapplied.feature_log.at(-1).params.placement_engine).toBeTruthy()
  expect(errors).toEqual([])
})
