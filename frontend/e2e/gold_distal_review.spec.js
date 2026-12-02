import { test, expect } from '@playwright/test'

// Only __e2e__gold-distal and its revisions may persist; global teardown removes
// both after success/failure. Screenshots stay in testInfo's cleaned output path.
test('distal evidence renders gold, atoms, provenance and keeps the open part unchanged', async ({ page }, testInfo) => {
  test.setTimeout(120000)
  await page.setViewportSize({ width: 1400, height: 1050 })
  await page.goto('/?doc=__e2e__gold-distal&geometryReview=gold-distal')
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(() => document.getElementById('welcome-screen')?.classList.add('hidden'))
  const snapshot = () => page.evaluate(() => JSON.stringify(window.__nadocTest.store.getState().currentDesign))
  const before = await snapshot()
  const modal = page.locator('#geometry-review')
  await expect(modal).toHaveAttribute('data-case','gold-distal',{timeout:60000})
  await expect(modal).toHaveAttribute('data-ready','true')
  await expect(modal.locator('canvas')).toHaveCount(4)
  await expect(modal.locator('[data-ref="metrics"]')).toContainText('15.073183')
  await expect(modal.locator('[data-ref="construction"]')).toContainText('Candidate F8: Attach to Overhang')
  await modal.screenshot({path:testInfo.outputPath('gold-distal-full.png')})
  console.log('Review screenshot:',testInfo.outputPath('gold-distal-full.png'))
  for (const id of ['current','candidate','difference','defects']) await modal.getByLabel(`${id} representation`,{exact:true}).selectOption('ballstick')
  await modal.screenshot({path:testInfo.outputPath('gold-distal-atoms.png')})
  console.log('Atom screenshot:',testInfo.outputPath('gold-distal-atoms.png'))
  await expect(modal.locator('[data-ref="defects"]')).not.toBeEmpty()
  expect(await snapshot()).toBe(before)
  await modal.getByRole('button',{name:'Close',exact:true}).click()
  await expect(modal.locator('canvas')).toHaveCount(0)
})
