import {test,expect} from '@playwright/test'
import {existsSync,readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

// Inventory: read-only design with saves intercepted, no downloads or job files.
// Session cache disabled by smoke config, temporary bridge key removed by global
// teardown. Screenshots go only to the configured Playwright output directory.
test('strain spectroscopy on a read-only optical trajectory fixture', async ({page},info)=>{
  const file='Plasmonic_test.nadoc'
  const source=new URL('../../workspace/'+file,import.meta.url)
  test.skip(!existsSync(source),'Local optical input unavailable')
  test.setTimeout(120000)
  const digest=()=>createHash('sha256').update(readFileSync(source)).digest('hex')
  const before=digest(), errors=[]
  page.on('pageerror',error=>{errors.push(error.message); console.error(error.message)})
  await page.setViewportSize({width:1500,height:900})
  await page.route(/^https?:\/\/[^/]+\/api\//,route=>/save/i.test(new URL(route.request().url()).pathname)
    ?route.fulfill({json:{identity_disposition:'confirmed'}}):route.continue())
  try {
    await page.goto('/?doc=__e2e__em-strain&open='+file+'&open-type=part')
    await page.waitForFunction(()=>window.__nadocTest?.nanoparticles.rendered().length===2,undefined,{timeout:40000})
    await page.evaluate(()=>window.__nadocTest.setRepresentation('cylinders'))
    for(const side of ['left','right']){
      const close=page.locator('#'+side+'-panel .sidebar-close:visible')
      while(await close.count())await close.first().click()
    }
    await page.locator('#right-tab-strip [data-tab="em"]').click()
    const panel=page.locator('#em-analysis-panel')
    await panel.locator('[data-shell]').selectOption('none')
    await page.evaluate(()=>{
      const fixture={key:'fixture',keys:[['__gold__',0],['__gold__',1]],frames:[24,24.05,25,26].map(
        d=>new Float32Array([0,0,0,1,0,0,0,0,1,d,0,0,1,0,0,0,0,1]))}
      Object.assign(window.__nadocOxdnaDisplay,{emTrajectory:()=>fixture,isActive:()=>true,activeJobId:()=>'optical-fixture'})
    })
    await page.screenshot({path:info.outputPath('off.png')})
    await panel.locator('[data-strain]').click()
    const tool=page.locator('.em-strain')
    await expect(tool.locator('[name=reference]')).toHaveValue('24')
    expect(await tool.locator('input[type=number]').evaluateAll(nodes=>nodes.every(n=>n.value && n.checkValidity()))).toBeTruthy()
    await page.screenshot({path:info.outputPath('defaults.png')})
    await tool.locator('[name=start]').fill('480')
    await tool.locator('[name=stop]').fill('600')
    await tool.locator('[type=submit]').click()
    await expect(tool.locator('tbody tr')).toHaveCount(3,{timeout:60000})
    await expect(tool.locator('[data-csv]')).toBeEnabled()
    await expect(tool.locator('[data-json]')).toBeEnabled()
    await tool.locator('[data-bin]').selectOption('0')
    await tool.locator('table').scrollIntoViewIfNeeded()
    await page.screenshot({path:info.outputPath('strain.png')})
    await tool.locator('[data-bin]').selectOption('frames')
    const lines=tool.locator('polyline[data-frame]')
    await expect(lines).toHaveCount(4)
    await expect(lines.last().locator('title')).toContainText('Frame 4 · 8.333%')
    expect(await lines.first().getAttribute('stroke')).not.toBe(await lines.last().getAttribute('stroke'))
    await tool.locator('svg').scrollIntoViewIfNeeded()
    await page.screenshot({path:info.outputPath('frames.png')})
    await tool.locator('[data-quantity]').selectOption('Scattering')
    await expect(lines).toHaveCount(4)
    await tool.locator('[data-bin]').selectOption('all')
    await expect(tool.locator('polyline')).toHaveCount(1)
    await tool.locator('[name=stride]').fill('2')
    await expect(tool.locator('[data-csv]')).toBeDisabled()
    expect(errors).toEqual([])
  } finally {expect(digest()).toBe(before)}
})
