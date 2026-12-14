import {test,expect} from '@playwright/test'

// Artifact inventory: all persisted sources are named __e2e__ and live in the
// isolated NADOC_T_JOIN_E2E_ROOT workspace. global-teardown removes parts,
// project histories and bridge credentials. The invoking validation harness
// removes the owned root (workspace/cache/screenshots) after pixel inspection,
// including failure paths. No Apply or authored Join is executed by this spec.

async function openPart(page, name) {
  await page.goto(`/?doc=${name}`)
  await page.waitForFunction(()=>Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button',{name:'File',exact:true}).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill(name)
  const saved=page.waitForResponse(r=>r.url().endsWith('/api/library/upload') && r.request().method()==='POST')
  await page.getByRole('button',{name:'Create',exact:true}).click()
  await (await saved).finished()
}

async function measure(page, selector, event, action, expected) {
  await page.evaluate(({selector,event})=>{
    const target=document.querySelector(selector)
    window.__directionTiming=new Promise(resolve=>{
      const begin=e=>{
        if(e.target!==target) return
        document.removeEventListener(event,begin,true)
        const start=performance.now()
        requestAnimationFrame(()=>requestAnimationFrame(()=>{
          const box=document.querySelector('[data-join-compatibility]'), rect=box.getBoundingClientRect()
          const style=getComputedStyle(box)
          resolve({ms:performance.now()-start,state:box.dataset.state,text:box.textContent,
            visible:!box.hidden && style.visibility!=='hidden' && style.display!=='none' && rect.width>0 && rect.height>0 && rect.top>=0 && rect.bottom<=innerHeight,
            parameters:window.__nadocTest.clusterJoin.getState().params})
        }))
      }
      document.addEventListener(event,begin,{capture:true})
    })
  },{selector,event})
  await action()
  const result=await page.evaluate(()=>window.__directionTiming)
  console.log('DIRECTION_FEEDBACK',JSON.stringify(result))
  expect(result.visible).toBe(true)
  expect(result.state).toBe(expected)
  expect(result.ms).toBeLessThan(200)
  return result
}

async function clickFace(page,name,faceId) {
  const point=await page.evaluate(async({name,faceId})=>{
    const tool=window.__nadocTest.clusterJoin,c=tool.getState().faceCatalog.find(c=>c.name===name)
    const f=c.faces.find(f=>f.id===faceId),p=f.center
    window.__nadocTest.applyCameraPoseForTest({position:p.map((v,i)=>v+f.normal[i]*100),target:p,up:Math.abs(f.normal[1])>.9?[0,0,1]:[0,1,0]})
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
    return tool.projectWorld(p)
  },{name,faceId})
  await page.mouse.click(point.x,point.y)
}

async function framePreview(page) {
  await page.evaluate(async()=>{
    const {Vector3,Box3}=await import('/node_modules/three/build/three.module.js')
    const tool=window.__nadocTest.clusterJoin,root=window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')
    const points=root.children.flatMap(m=>m.userData.path??[]).map(p=>new Vector3(...p))
    const box=new Box3().setFromPoints(points),center=box.getCenter(new Vector3())
    const direction=new Vector3(1,.3,.6).normalize(),up=new Vector3(0,1,0)
    const right=new Vector3().crossVectors(direction.clone().negate(),up).normalize()
    const popup=document.querySelector('[data-tool-panel="cluster-join-panel"]').getBoundingClientRect()
    const canvas=document.querySelector('#canvas').getBoundingClientRect()
    const left=Math.max(popup.right,canvas.left)+30,rightEdge=canvas.right-30,desired=(left+rightEdge)/2
    let target=center.clone(),distance=box.getSize(new Vector3()).length()*2
    const pose=()=>window.__nadocTest.applyCameraPoseForTest({position:target.clone().addScaledVector(direction,distance).toArray(),target:target.toArray(),up:up.toArray(),fov:35})
    pose()
    for(let i=0;i<8;i++) {
      const projected=points.map(v=>tool.projectWorld(v.toArray()))
      const xs=projected.map(p=>p.x),ys=projected.map(p=>p.y)
      const factor=Math.max((Math.max(...xs)-Math.min(...xs))/((rightEdge-left)*.8),
        (Math.max(...ys)-Math.min(...ys))/((canvas.height-80)*.8))
      if(factor>1){distance*=factor*1.1;pose();continue}
      const p=tool.projectWorld(center.toArray()),q=tool.projectWorld(center.clone().add(right).toArray()),r=tool.projectWorld(center.clone().add(up).toArray())
      target.addScaledVector(right,-(desired-(Math.max(...xs)+Math.min(...xs))/2)/(q.x-p.x))
      target.addScaledVector(up,-(canvas.top+canvas.height/2-(Math.max(...ys)+Math.min(...ys))/2)/(r.y-p.y))
      pose()
    }
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
    const projected=points.map(p=>tool.projectWorld(p.toArray()))
    if(!projected.every(q=>q.x>left && q.x<rightEdge && q.y>canvas.top && q.y<canvas.bottom))throw new Error(`Preview is occluded or outside the viewport: ${JSON.stringify({left,rightEdge,top:canvas.top,bottom:canvas.bottom,projected})}`)
  })
}

test('HC3 maximum-depth direction verdict is visible before delayed native solving',async({page},testInfo)=>{
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  // Hold the expensive solve: changing inputs must not wait for its response.
  const pending=[]
  await page.route('**/api/design/cluster-join/preview',async route=>{
    await new Promise(resolve=>pending.push(resolve))
    await route.abort().catch(()=>{})
  })
  try {
    await openPart(page,'__e2e__join_direction_feedback')
    const proof=await page.evaluate(async()=>{
      const api=await import('/src/api/client.js')
      const response=await api._request('POST','/test/join-direction/source?shape=hc3',{})
      await api._syncFromDesignResponse(response);await api.getDesign()
      return response.fixture_history
    })
    expect(proof).toBe('verified')
    await page.getByRole('button',{name:'Tools',exact:true}).hover()
    await page.locator('#menu-tools-join').click()
    await page.locator('#join-method').selectOption('end_to_side')
    await expect.poll(()=>page.evaluate(()=>window.__nadocTest.clusterJoin.getState().faceCatalog.length)).toBe(2)
    await clickFace(page,'Crossbar','hc-6');await clickFace(page,'Crossbar','hc-6')
    await clickFace(page,'Stem','end')
    await page.locator('#join-corner-depth').fill('2')
    await page.locator('#join-attachment-bp').fill('110')
    await measure(page,'#canvas','pointerdown',()=>clickFace(page,'Stem','end'),'compatible')
    await expect.poll(()=>pending.length).toBeGreaterThan(0)
    const count=await page.evaluate(()=>window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')?.children.filter(m=>m.name==='join-miter-path').length)
    expect(count).toBe(28)
    const samples=[]
    for(const bp of [111,110,112,110]) samples.push(await measure(page,'#join-attachment-bp','input',()=>page.locator('#join-attachment-bp').fill(String(bp)),'compatible'))
    for(const angle of ['75','105','90']) samples.push(await measure(page,'#join-intersection-angle','input',()=>page.locator('#join-intersection-angle').fill(angle),'compatible'))
    for(const roll of ['30','0','30','0']) samples.push(await measure(page,'#join-rotation-deg','change',()=>page.locator('#join-rotation-deg').selectOption(roll),roll==='0'?'compatible':'incompatible'))
    for(const depth of ['1.5','2']) samples.push(await measure(page,'#join-corner-depth','input',()=>page.locator('#join-corner-depth').fill(depth),'compatible'))
    await expect(page.locator('[data-join-apply]')).toBeDisabled()
    await framePreview(page)
    await page.screenshot({path:testInfo.outputPath('hc3-direction-compatible.png')})
    await measure(page,'#join-rotation-deg','change',()=>page.locator('#join-rotation-deg').selectOption('30'),'incompatible')
    await framePreview(page)
    await page.screenshot({path:testInfo.outputPath('hc3-alignment-incompatible.png')})
    console.log('DIRECTION_SUMMARY',JSON.stringify({samples:samples.length,min:Math.min(...samples.map(s=>s.ms)),max:Math.max(...samples.map(s=>s.ms)),source_history:proof,corner_pairs:count}))
    expect(errors).toEqual([])
    await page.locator('[data-join-cancel]').click()
    expect(await page.evaluate(()=>window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview'))).toBeUndefined()
  } finally {
    pending.forEach(resolve=>resolve())
    await page.unrouteAll({behavior:'ignoreErrors'}).catch(()=>{})
  }
})

test('equal-width forbidden reciprocal directions are visibly rejected without a solve',async({page},testInfo)=>{
  const solves=[]
  await page.route('**/api/design/cluster-join/preview',async route=>{solves.push(route.request().postDataJSON());await route.abort()})
  await openPart(page,'__e2e__join_direction_rejection')
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    const response=await api._request('POST','/test/join-direction/source?shape=hex',{})
    if(response.fixture_history!=='verified')throw new Error('Fixture replay not verified')
    await api._syncFromDesignResponse(response);await api.getDesign()
  })
  await page.getByRole('button',{name:'Tools',exact:true}).hover();await page.locator('#menu-tools-join').click()
  await page.locator('#join-method').selectOption('end_to_side')
  const choice=page.locator('#join-face-choice')
  await choice.selectOption({label:'Crossbar'});await choice.selectOption('hc-1');await choice.selectOption({label:'Stem'})
  await page.locator('#join-corner-depth').fill('0.5')
  await choice.selectOption('end')
  const result=await measure(page,'#join-rotation-deg','change',()=>page.locator('#join-rotation-deg').selectOption('30'),'incompatible')
  expect(result.text).toContain('scaffold to staple')
  await framePreview(page)
  await page.screenshot({path:testInfo.outputPath('directed-attachment-incompatible.png')})
  await expect(page.locator('[data-join-apply]')).toBeDisabled()
  await page.waitForTimeout(250)
  expect(solves.filter(r=>r.rotation_deg===30)).toEqual([])
  await page.locator('[data-join-cancel]').click()
})
