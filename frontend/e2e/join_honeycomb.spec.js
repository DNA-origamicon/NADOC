import { previewLegacyJoin, applyLegacyJoin } from './helpers/legacy_join.js'
import {test,expect} from '@playwright/test'

test.use({deviceScaleFactor:0.5})
test('Honeycomb face selection and legacy half-layer Join routing and replay',async({page},testInfo)=>{
  test.setTimeout(300000)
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
  await expect(panel.locator('#join-method')).toHaveValue('phase_join')
  await page.waitForFunction(()=>window.__nadocTest.scene.getObjectByName('join-face-selector')?.children.length===2)
  const depth=panel.locator('#join-corner-depth')
  await expect(depth).toHaveAttribute('step','0.5');await expect(depth).toHaveAttribute('min','0.5')
  await expect(panel.locator('[data-turn]')).toHaveCount(4)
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
  await expect(depth).toHaveValue('0.5')
  const {preview:report,request}=await previewLegacyJoin(page,{method:'end_to_side',algorithm_version:6,
    side_face:'hc-0',end_face:'end',rotation_deg:180,attachment_bp:48,corner_depth:.5})
  expect(report.valid,JSON.stringify(report.errors)).toBe(true)
  expect(report.geometry.join_clashes).toBe(0);expect(report.geometry.ring_piercings).toBe(0)
  expect(report.cuts).toHaveLength(4);expect(report.rotation_deg).toBe(180)
  expect(report.native_preview.component_kind).toBe('corner-preview-dna')
  await applyLegacyJoin(page,request)
  await page.screenshot({path:testInfo.outputPath('honeycomb-full.png')})
  const audit=await page.evaluate(async()=>{const api=await import('/src/api/client.js');return api._request('GET','/test/corner-t/audit')})
  expect(audit.status,JSON.stringify(audit)).toBe('verified')
  const getDesign=()=>page.evaluate(async()=>(await import('/src/state/store.js')).store.getState().currentDesign)
  async function routeScaffold(mode) {
    await page.getByRole('button',{name:'Tools',exact:true}).hover()
    await page.locator('#menu-item-tools .submenu-item').filter({hasText:/^Routing/}).first().hover()
    await page.locator('#menu-routing-scaffold-ends').click()
    await expect(page.locator('#autoscaffold-modal')).toBeVisible()
    await page.locator(`input[name="as-mode"][value="${mode}"]`).check()
    const response=page.waitForResponse(r=>r.url().endsWith(`/api/design/auto-scaffold-${mode}`)&&r.request().method()==='POST')
    await page.locator('#as-run').click()
    return response
  }
  const original=await getDesign()
  const refused=await routeScaffold('seamless')
  expect(refused.status()).toBe(422)
  expect((await refused.json()).detail).toContain('separate scaffold loop through helices')
  await expect.poll(async()=>(await getDesign()).feature_log.length).toBe(original.feature_log.length)
  expect((await getDesign()).strands).toEqual(original.strands)
  const routed=await routeScaffold('seamed')
  expect(routed.ok(),await routed.text()).toBe(true)
  await expect.poll(async()=>(await getDesign()).strands.filter(s=>s.strand_type==='scaffold'&&!s.is_reference).length).toBe(1)
  const after=await getDesign()
  expect(after.feature_log.at(-1).params.join_geometry_validation).toBe(1)
  expect(after.forced_ligations).toEqual(original.forced_ligations)
  await page.screenshot({path:testInfo.outputPath('honeycomb-routed.png')})
  const routedAudit=await page.evaluate(async()=>{const api=await import('/src/api/client.js');return api._request('GET','/test/corner-t/audit')})
  expect(routedAudit.status,JSON.stringify(routedAudit)).toBe('verified')
  // A native 120° Join is valid before routing, but its old F6 result pierced a ring.
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    await api._syncFromDesignResponse(await api._request('POST','/test/corner-t/source?joined_angle=120',{}));await api.getDesign()
  })
  const cornerInput=await getDesign()
  const recovered=await routeScaffold('seamed')
  expect(recovered.ok(),await recovered.text()).toBe(true)
  await expect.poll(async()=>(await getDesign()).feature_log.at(-1).params.join_corner_preservation).toBe(1)
  const cornerRouted=await getDesign()
  expect(cornerRouted.feature_log.at(-1).params.join_corner_preservation).toBe(1)
  expect(cornerRouted.strands.filter(s=>s.strand_type==='scaffold'&&!s.is_reference)).toHaveLength(1)
  expect(cornerRouted.forced_ligations).toEqual(cornerInput.forced_ligations)
  const recoveredAudit=await page.evaluate(async()=>{const api=await import('/src/api/client.js');return api._request('GET','/test/corner-t/audit')})
  expect(recoveredAudit.status,JSON.stringify(recoveredAudit)).toBe('verified')
  const preservedStatus=await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    const s=(await import('/src/state/store.js')).store.getState()
    return api._request('GET',`/design/corner-status?expected_design_id=${encodeURIComponent(s.currentDesign.id)}`)
  })
  expect(preservedStatus.corner_background?.status,JSON.stringify(preservedStatus.corner_background)).not.toBe('issues')
  await expect.poll(async()=>page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    const s=(await import('/src/state/store.js')).store.getState()
    return (await api._request('GET',`/design/corner-status?expected_design_id=${encodeURIComponent(s.currentDesign.id)}`)).corner_background?.status
  }),{timeout:60000}).toBe('validated')
  await page.screenshot({path:testInfo.outputPath('honeycomb-routed.png')})
  expect(errors).toEqual([])
  console.log('HONEYCOMB_JOIN',JSON.stringify({depth:.5,rotation:180,geometry:report.geometry,replay:audit.status,library:report.corner_library,
    seamed:'passed',seamless:'infeasible; original retained',recovered120:'passed; solved corners preserved',routedReplay:routedAudit.status}))
})

test('Saved honeycomb control reopens with the same geometry provider',async({page},testInfo)=>{
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto('/?doc=__e2e__hc_saved_control')
  await page.waitForFunction(()=>Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button',{name:'File',exact:true}).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__hc_saved_control')
  const saved=page.waitForResponse(r=>r.url().endsWith('/api/library/upload')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'Create',exact:true}).click()
  await (await saved).finished()
  const getDesign=()=>page.evaluate(async()=>(await import('/src/state/store.js')).store.getState().currentDesign)
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    await api._syncFromDesignResponse(await api._request('POST','/test/corner-t/saved-hc-control',{}));await api.getDesign()
    window.__nadocTest.applyCameraPoseForTest({position:[100,60,100],target:[0,0,20],up:[0,1,0]})
  })
  await expect.poll(async()=>(await getDesign()).helices.length).toBe(12)
  // Successful background checks are silent. Wait for the actual provider
  // result and reject a provider mismatch whether or not a toast was drawn.
  const status=()=>page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    const d=(await import('/src/state/store.js')).store.getState().currentDesign
    const result=await api._request('GET','/design/corner-status?expected_design_id='+encodeURIComponent(d.id))
    return result?.corner_background
  })
  let result
  await expect.poll(async()=>{
    result=await status()
    return result?.status
  }).toMatch(/^(validated|complete|issues)$/)
  expect(result.detail || '').not.toContain('provider changed')
  expect(result.retryable).not.toBe(true)
  await expect(page.locator('[data-testid=corner-background-status]').filter({hasText:'provider changed'})).toHaveCount(0)
  await page.screenshot({path:testInfo.outputPath('honeycomb-saved-control.png')})
  expect(errors).toEqual([])
})
