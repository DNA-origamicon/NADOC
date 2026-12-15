import { test, expect } from '@playwright/test'

for (const representation of process.env.NADOC_JOIN_HOVER_REP ? [process.env.NADOC_JOIN_HOVER_REP] : ['Full', 'Cylinders']) {
  test(`End to side nearby cluster hover in ${representation}`, async ({page}, testInfo) => {
    await page.goto('/?doc=__e2e__corner_t')
    await page.waitForFunction(() => Boolean(window.__nadocTest?.clusterJoin))
    await page.getByRole('button', {name:'File',exact:true}).hover()
    await page.locator('#menu-file-new').click()
    await page.locator('#new-design-name').fill('__e2e__join_hover')
    await page.getByRole('button', {name:'Create',exact:true}).click()
    await expect(page.locator('#welcome-screen')).not.toBeVisible()
    await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      await api._syncFromDesignResponse(await api._request('POST','/test/corner-t/source',{}))
      await api.getDesign()
      window.__nadocTest.applyCameraPoseForTest({position:[65,-55,65], target:[3,-4,16], up:[0,1,0]})
    })
    await page.keyboard.press(representation === 'Full' ? 'F4' : 'F2')
    await page.getByRole('button',{name:'Tools',exact:true}).hover()
    await page.locator('#menu-tools-join').click()
    const panel=page.locator('#cluster-join-panel')
    await expect(panel.locator('#join-method')).toBeEnabled()
    await expect(panel.locator('#join-method')).toHaveValue('phase_join')
    console.log('AFTER_METHOD',representation,await page.locator('[id^=menu-view-].is-checked').evaluateAll(nodes=>nodes.map(n=>n.id)))
    if (representation === 'Cylinders') await page.keyboard.press('F2')
    await expect(page.locator(representation === 'Full' ? '#menu-view-detail-full' : '#menu-view-detail-cylinders')).toHaveClass(/is-checked/)
    const point = await page.evaluate(async () => {
      const tool=window.__nadocTest.clusterJoin
      const entry=tool.getState().faceCatalog.find(c=>c.name==='Crossbar')
      const face=entry.faces.find(f=>f.id==='row-')
      const axis=entry.faces.find(f=>f.id==='end').normal
      const point=face.center.map((v,i)=>v+axis[i]*10)
      window.__nadocTest.applyCameraPoseForTest({position:point.map((v,i)=>v+face.normal[i]*70),target:point,up:[0,0,1]})
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
      return tool.projectWorld(point)
    })
    // Hover only. No click, direct selector call, or forced highlight.
    for (const offset of [0,12,50,100]) {
      expect(await page.evaluate(p=>document.elementFromPoint(p.x,p.y)?.id,{x:point.x+offset,y:point.y})).toBe('canvas')
      await page.mouse.move(point.x+offset,point.y)
      await page.waitForTimeout(250)
      const result=await page.evaluate(() => {
        const mesh=window.__nadocTest.scene.getObjectByName('previewGlow')
        return {count:mesh?.count, visible:mesh?.visible, opacity:mesh?.material.opacity,
          cursor:document.querySelector('#canvas').style.cursor,
          stage:window.__nadocTest.clusterJoin.getState().faceStage}
      })
      console.log('HOVER_RESULT',JSON.stringify({representation,offset,...result}))
      expect.soft(result.count).toBeGreaterThan(100)
      if(offset===100) await page.screenshot({path:testInfo.outputPath(representation==='Full'?'join-picking.png':'join-side-cluster.png')})
    }
    await expect.poll(()=>page.evaluate(()=>window.__nadocTest.scene.getObjectByName('previewGlow')?.count??0),{timeout:3000}).toBeGreaterThan(100)
    await page.mouse.move(1000,100)
    await expect.poll(()=>page.evaluate(()=>window.__nadocTest.scene.getObjectByName('previewGlow')?.count??0)).toBe(0)
  })
}
