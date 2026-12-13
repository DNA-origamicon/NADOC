import { test, expect } from '@playwright/test'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'
import { inspectViewport } from './helpers/viewport_validation.js'

// The isolated launcher removes workspace/revision stores, profiles and caches
// in finally. Only explicitly requested PNG review evidence persists outside it.
test('algebraic attachment renders and survives save/reload', async ({page})=>{
  test.setTimeout(180000)
  const errors=trackConsoleErrors(page)
  await loadScaffoldedPart(page,{doc:'__e2e__np-algebraic-start',name:'np-algebraic-start'})
  const id=await page.evaluate(async()=>{
    const api=await import('/src/api/client.js'),t=window.__nadocTest
    const h=t.store.getState().currentDesign.helices[0]
    await api.addStrand({domains:[{helix_id:h.id,start_bp:99,end_bp:90,direction:'REVERSE'}]})
    await api.extrudeOverhang({helixId:h.id,bpIndex:90,direction:'REVERSE',isFivePrime:false,neighborRow:0,neighborCol:1,lengthBp:12})
    await api.assignScaffoldSequence('M13mp18')
    const overhang=t.store.getState().currentDesign.overhangs[0].id
    await (await import('/src/api/overhang_endpoints.js')).patchOverhang(overhang,{sequence:'ACGTACGTACGT'})
    const id=(await t.nanoparticles.create(20)).nanoparticle_id
    await t.nanoparticles.conjugation.apply(id,{scheme:'direct_thiol',sequence:'ACGTACGTACGT',count:3,attach_end:'5p',seed:1})
    await api.attachNanoparticleToOverhang(id,overhang)
    return id
  })
  const file=`${process.env.NADOC_HISTORY_E2E_ROOT}/workspace/__e2e__np-algebraic-reopened.nadoc`
  await page.evaluate(async file=>{
    const api=await import('/src/api/client.js')
    await api.saveDesign(file); await api.loadDesign(file)
  },file)
  const camera=await page.evaluate(id=>{
    const t=window.__nadocTest,d=t.store.getState().currentDesign
    if(d.feature_log.at(-1).op_kind!=='nanoparticle-attach-overhang')throw new Error('Attachment history missing')
    if(!d.nanoparticle_connection_versions.some(v=>v.nanoparticle_id===id&&v.applied))throw new Error('Attachment missing')
    const points=t.store.getState().currentGeometry.map(n=>n.backbone_position)
    const lo=[0,1,2].map(i=>Math.min(...points.map(p=>p[i]))),hi=[0,1,2].map(i=>Math.max(...points.map(p=>p[i])))
    const target=lo.map((v,i)=>(v+hi[i])/2),span=Math.max(...hi.map((v,i)=>v-lo[i]))
    const pose={target,position:target.map((v,i)=>v+span*[1.5,.8,1][i])}
    t.applyCameraPoseForTest(pose)
    return pose
  },id)
  expect((await inspectViewport(page)).status).toBe('visible')
  if(process.env.NADOC_NP_START_SCREENSHOT)await page.screenshot({path:process.env.NADOC_NP_START_SCREENSHOT})
  await page.evaluate(p=>window.__nadocTest.applyCameraPoseForTest({position:p.position.map((v,i)=>v+(i===0?100000:0)),target:p.target.map((v,i)=>v+(i===0?100000:0))}),camera)
  expect((await inspectViewport(page)).status).toBe('out-of-view')
  await page.evaluate(p=>window.__nadocTest.applyCameraPoseForTest(p),camera)
  expect((await inspectViewport(page)).status).toBe('visible')
  await page.evaluate(async()=>{await (await import('/src/api/client.js')).createDesign('__e2e__np-start-empty')})
  expect((await inspectViewport(page)).status).toBe('empty-model')
  expect(errors).toEqual([])
})
