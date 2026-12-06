import path from 'node:path'
import { test, expect } from '@playwright/test'
import { loadScaffoldedPart } from './helpers/scene_harness.js'

// Public authoring only. All saved parts, assembly sessions, project revisions,
// verification jobs and browser output belong to the launcher's temporary root;
// its finally block deletes the complete root, including on test failure.
test('file-source nanoparticles render in ten repeated instances after reopen',async({page,request})=>{
  test.setTimeout(180000)
  const doc='__e2e__assembly-nanoparticles',errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await loadScaffoldedPart(page,{doc,name:doc})
  await page.evaluate(async file=>{
    const api=await import('/src/api/client.js'), {store}=window.__nadocTest
    const check=result=>{if(!result)throw new Error(JSON.stringify(store.getState().lastError));return result}
    check(await api.createGoldNanosphere(10))
    check(await api.saveDesign(file))
    check(await api.createAssembly('__e2e__assembly-nanoparticles'))
    await window.__nadocTest.enterAssemblyMode()
    check(await api.addInstance({name:'NP part',source:{type:'file',path:file}}))
    check(await api.createAssemblyPattern('linear-pattern',{
      instance_ids:[store.getState().currentAssembly.instances[0].id],
      expected_assembly_id:store.getState().currentAssembly.id,
      expected_revision:api.assemblyPatternRevision(),
      expected_feature_ids:store.getState().currentAssembly.feature_log.map(f=>f.id),
      parameters:{instances:10,spacing:25,direction:'X'},
    }))
    check(await api.importAssembly(await api.getAssemblyContent()))
  },path.join(process.env.NADOC_HISTORY_E2E_ROOT,'workspace','__e2e__np-part.nadoc'))
  const particles=()=>page.evaluate(()=>{
    const scene=window.__nadocTest.scene, result=[];scene.updateMatrixWorld(true)
    scene.traverse(o=>{if(o.userData.nanoparticleId&&o.userData.assemblyInstance){
      let visible=true;for(let p=o;p;p=p.parent)visible&&=p.visible
      result.push({instance:o.userData.assemblyInstance,position:[o.matrixWorld.elements[12],o.matrixWorld.elements[13],o.matrixWorld.elements[14]],visible})
    }});return result
  })
  await expect.poll(async()=>(await particles()).filter(p=>p.visible).length).toBe(10)
  expect(new Set((await particles()).map(p=>p.position.join(','))).size).toBe(10)
  const first=(await particles())[0]
  await page.evaluate(async id=>{
    const api=await import('/src/api/client.js'), instance=window.__nadocTest.store.getState().currentAssembly.instances.find(i=>i.id===id)
    const values=[...instance.transform.values];values[7]+=17
    await api.patchInstance(id,{transform:{values},representation:'cylinders'})
  },first.instance)
  await expect.poll(async()=>(await particles()).find(p=>p.instance===first.instance)?.position[1]).toBeCloseTo(first.position[1]+17)
  await page.evaluate(async id=>{const api=await import('/src/api/client.js');await api.patchInstance(id,{visible:false})},first.instance)
  await expect.poll(async()=>(await particles()).filter(p=>p.visible).length).toBe(9)
  const headers={'X-NADOC-Doc':doc},base='http://127.0.0.1:8004/api/assembly/features/verification/jobs'
  const start=await request.post(base,{headers});expect(start.status()).toBe(202)
  const job=(await start.json()).job_id
  await expect.poll(async()=>(await(await request.get(`${base}/${job}`,{headers})).json()).status,{timeout:60000}).toBe('complete')
  expect((await(await request.get(`${base}/${job}`,{headers})).json()).result.status).toBe('verified')
  await request.delete(`${base}/${job}`,{headers})
  expect(errors).toEqual([])
})
