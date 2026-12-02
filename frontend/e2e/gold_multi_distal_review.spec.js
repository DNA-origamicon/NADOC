import { test, expect } from '@playwright/test'

// The __e2e__gold-multi-distal document/revisions are cleaned by global teardown.
// Screenshots use only testInfo.outputPath, cleaned by the configured reporter.
test('four-anchor review exposes every constraint and leaves the open design unchanged', async ({ page }, testInfo) => {
  test.setTimeout(180000)
  const errors = []
  page.on('pageerror',e=>errors.push(e.message))
  await page.setViewportSize({ width:1400,height:1050 })
  await page.goto('/?doc=__e2e__gold-multi-distal')
  await page.waitForFunction(()=>!!window.__nadocTest)
  await page.evaluate(()=>document.getElementById('welcome-screen')?.classList.add('hidden'))
  const snapshot = ()=>page.evaluate(()=>JSON.stringify(window.__nadocTest.store.getState().currentDesign))
  const before = await snapshot()
  await page.locator('#menu-bar > .menu-item').filter({has:page.getByRole('button',{name:'Help',exact:true})}).hover()
  await page.locator('#menu-help-geometry-review').click()
  const modal = page.locator('#geometry-review')
  await modal.getByLabel('Review case',{exact:true}).selectOption('gold-multi-distal')
  await expect(modal).toHaveAttribute('data-case','gold-multi-distal',{timeout:90000})
  await expect(modal).toHaveAttribute('data-ready','true')
  await expect(modal.locator('canvas')).toHaveCount(4)
  for (let i=1;i<=4;i++) {
    await expect(modal.locator('[data-ref="metrics"]')).toContainText(`Attachment ${i}: closure error`)
    await expect(modal.locator('[data-ref="metrics"]')).toContainText(`Attachment ${i}: export root bond`)
  }
  await expect(modal.locator('[data-ref="metrics"]')).toContainText('17.167133')
  await modal.screenshot({path:testInfo.outputPath('gold-multi-full.png')})
  console.log('Full review screenshot:',testInfo.outputPath('gold-multi-full.png'))
  for (const id of ['current','candidate','difference','defects']) await modal.getByLabel(`${id} representation`,{exact:true}).selectOption('ballstick')
  await modal.getByRole('button',{name:'Focus attachments',exact:true}).click()
  await modal.screenshot({path:testInfo.outputPath('gold-multi-atoms.png')})
  console.log('Atom review screenshot:',testInfo.outputPath('gold-multi-atoms.png'))
  expect(await snapshot()).toBe(before)
  expect(errors).toEqual([])
  await modal.getByRole('button',{name:'Close',exact:true}).click()
  await expect(modal.locator('canvas')).toHaveCount(0)
})
