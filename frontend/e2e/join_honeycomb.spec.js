import {test,expect} from '@playwright/test'

test('honeycomb half-depth, 30° rejection, native Full solution, Apply and replay',async({page},testInfo)=>{
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  await page.goto('/?doc=__e2e__honeycomb_join')
  await page.waitForFunction(()=>Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button',{name:'File',exact:true}).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__honeycomb_join')
  const saved=page.waitForResponse(r=>r.url().endsWith('/api/library/upload')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'Create',exact:true}).click();await(await saved).finished()
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    await api._syncFromDesignResponse(await api._request('POST','/test/corner-t/source',{}));await api.getDesign()
  })
  await page.waitForFunction(async()=>{
    const s=(await import('/src/state/store.js')).store.getState()
    return s.currentDesign?.lattice_type==='HONEYCOMB' && Object.keys(s.currentHelixAxes??{}).length===32
  })
  await page.getByRole('button',{name:'Tools',exact:true}).hover();await page.locator('#menu-tools-join').click()
  const panel=page.locator('#cluster-join-panel')
  await expect(panel.locator('#join-method')).toBeEnabled()
  await panel.locator('#join-method').selectOption('end_to_side')
  await page.waitForFunction(()=>window.__nadocTest.scene.getObjectByName('join-face-selector')?.children.length===2)
  const depth=panel.locator('#join-corner-depth'),roll=panel.locator('#join-rotation-deg')
  await expect(depth).toHaveAttribute('step','0.5');await expect(depth).toHaveAttribute('min','0.5')
  await expect(roll).toBeVisible();await expect(roll.locator('option')).toHaveCount(12)
  // Real viewport clicks test both magnetic cluster selection and HC hull normals.
  async function clickFace(name,faceId) {
    const point=await page.evaluate(async({name,faceId})=>{
      const tool=window.__nadocTest.clusterJoin,c=tool.getState().faceCatalog.find(c=>c.name===name)
      const f=c.faces.find(f=>f.id===faceId),p=f.center
      window.__nadocTest.applyCameraPoseForTest({position:p.map((v,i)=>v+f.normal[i]*70),target:p,
        up:Math.abs(f.normal[1])>.9?[0,0,1]:[0,1,0]})
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
      return tool.projectWorld(p)
    },{name,faceId})
    const stage=await page.evaluate(()=>window.__nadocTest.clusterJoin.getState().faceStage)
    if(stage.endsWith('cluster')) {
      point.x+=8;await page.mouse.move(point.x,point.y)
      await expect.poll(()=>page.evaluate(()=>window.__nadocTest.scene.getObjectByName('previewGlow')?.count??0)).toBeGreaterThan(0)
    }
    await page.mouse.click(point.x,point.y)
  }
  await clickFace('Crossbar','hc-0')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.clusterJoin.getState().faceStage)).toBe('side-face')
  await page.screenshot({path:testInfo.outputPath('honeycomb-hull.png')})
  // The rotated supporting facets are real selectable faces in this catalog.
  expect(await page.evaluate(()=>window.__nadocTest.clusterJoin.getState().faceCatalog[0].faces.some(f=>f.id==='hc-1'))).toBe(true)
  await clickFace('Crossbar','hc-0');await clickFace('Stem','end')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.clusterJoin.getState().faceStage)).toBe('end-face')
  await depth.fill('0.5');await panel.locator('#join-attachment-bp').fill('48')
  await clickFace('Stem','end')
  await roll.selectOption('30')
  await expect(panel.locator('[data-join-apply]')).toBeDisabled()
  await expect.poll(()=>panel.locator('[data-join-help]').getAttribute('title')).toContain('width')
  expect(await page.evaluate(()=>Boolean(window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')))).toBe(false)
  await page.screenshot({path:testInfo.outputPath('honeycomb-rotation-rejection.png')})
  let release;const gate=new Promise(r=>{release=r})
  await page.route('**/api/design/cluster-join/preview',async route=>{await gate;await route.continue()})
  await roll.selectOption('180')
  await expect(depth).toHaveAttribute('max','2')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')?.children.filter(m=>m.name==='join-miter-path').length)).toBe(4)
  await depth.fill('1')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')?.children.filter(m=>m.name==='join-miter-path').length)).toBe(8)
  await depth.fill('2.5')
  await expect(panel.locator('[data-join-apply]')).toBeDisabled()
  await expect.poll(()=>panel.locator('[data-join-help]').getAttribute('title')).toContain('Maximum corner depth')
  await depth.fill('0.5')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.clusterJoin.getState().arrangements.length)).toBe(1)
  const framing=await page.evaluate(async()=>{
    const {Vector3,Box3}=await import('/node_modules/three/build/three.module.js')
    const tool=window.__nadocTest.clusterJoin,root=window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')
    const points=root.children.filter(m=>m.userData.path).flatMap(m=>m.userData.path).map(p=>new Vector3(...p))
    const center=new Box3().setFromPoints(points).getCenter(new Vector3())
    const direction=new Vector3(1,.22,.15).normalize(),up=new Vector3(0,1,0)
    const right=new Vector3().crossVectors(direction.clone().negate(),up).normalize()
    const popup=document.querySelector('[data-tool-panel="cluster-join-panel"]').getBoundingClientRect()
    const canvas=document.querySelector('#canvas').getBoundingClientRect()
    const left=popup.right+30,rightEdge=canvas.right-30,desired=(left+rightEdge)/2
    let target=center.clone(),distance=100
    const pose=()=>window.__nadocTest.applyCameraPoseForTest({position:target.clone().addScaledVector(direction,distance).toArray(),target:target.toArray(),up:up.toArray(),fov:35})
    pose()
    for(let i=0;i<3;i++) {
      const p=tool.projectWorld(center.toArray()),q=tool.projectWorld(center.clone().add(right).toArray())
      target.addScaledVector(right,-(desired-p.x)/(q.x-p.x));pose()
      const xs=points.map(v=>tool.projectWorld(v.toArray()).x)
      const factor=(Math.max(...xs)-Math.min(...xs))/(rightEdge-left)
      if(factor>1) {distance*=factor*1.1;pose()}
    }
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
    return {left,right:rightEdge,projected:points.map(v=>tool.projectWorld(v.toArray()))}
  })
  expect(framing.projected.every(p=>p.x>framing.left && p.x<framing.right)).toBe(true)
  console.log('Unobstructed geometry-derived framing',JSON.stringify({left:framing.left,right:framing.right}))
  await page.screenshot({path:testInfo.outputPath('honeycomb-miter.png')})
  const response=page.waitForResponse(r=>r.url().endsWith('/api/design/cluster-join/preview')&&r.request().postDataJSON()?.corner_depth===.5)
  release()
  const report=await(await response).json()
  expect(report.valid,JSON.stringify(report.errors)).toBe(true)
  expect(report.geometry.join_clashes).toBe(0);expect(report.geometry.ring_piercings).toBe(0)
  expect(report.cuts).toHaveLength(4);expect(report.rotation_deg).toBe(180)
  await expect(panel.locator('[data-join-apply]')).toBeEnabled()
  expect(await page.evaluate(()=>Boolean(window.__nadocTest.scene.getObjectByName('corner-full-preview')))).toBe(true)
  await page.screenshot({path:testInfo.outputPath('honeycomb-full.png')})
  const applied=page.waitForResponse(r=>r.url().endsWith('/api/design/cluster-join/apply'))
  await panel.locator('[data-join-apply]').click();expect((await applied).ok()).toBe(true)
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.clusterJoin.getState().active)).toBe(false)
  const audit=await page.evaluate(async()=>{const api=await import('/src/api/client.js');return api._request('GET','/test/corner-t/audit')})
  expect(audit.status,JSON.stringify(audit)).toBe('verified')
  expect(errors).toEqual([])
  console.log('HONEYCOMB_JOIN',JSON.stringify({depth:.5,rotation:180,geometry:report.geometry,replay:audit.status,library:report.corner_library}))
})
