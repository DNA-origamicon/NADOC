import path from 'node:path'
import { expect, test } from '@playwright/test'
import { loadScaffoldedPart } from './helpers/scene_harness.js'

// Only public recorded authoring operations. The isolated launcher owns all
// __e2e__ documents, project stores, caches and browser output and removes its
// entire temporary root in finally, including on failure. No source-file edits.
test('generate for an unsequenced overhang and apply one conjugate retains the binding after reopen',async({page,request})=>{
  test.setTimeout(180000)
  const doc='__e2e__history-bend', errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await loadScaffoldedPart(page,{doc,name:'np-generated-binding'})
  const ids=await page.evaluate(async()=>{
    const api=await import('/src/api/client.js'), t=window.__nadocTest
    const check=result=>{if(!result)throw new Error(JSON.stringify(t.store.getState().lastError));return result}
    check(await api.assignScaffoldSequence('M13mp18'))
    const helix=t.store.getState().currentDesign.helices[0]
    check(await api.addStrand({domains:[{helix_id:helix.id,start_bp:99,end_bp:90,direction:'REVERSE'}]}))
    check(await api.extrudeOverhang({helixId:helix.id,bpIndex:90,direction:'REVERSE',isFivePrime:false,neighborRow:0,neighborCol:1,lengthBp:10}))
    const target=t.store.getState().currentDesign.overhangs[0]
    if(target.sequence)throw new Error('Expected an unsequenced target')
    const particle=check(await t.nanoparticles.create(30)).nanoparticle_id
    await t.nanoparticles.conjugation.open(particle)
    return {particle,target:target.id}
  })
  await page.locator('#np-conj-overhangs .ohc-list-row').first().click()
  await expect(page.locator('#np-conj-length')).toHaveValue('10')
  await page.locator('#np-conj-generate').click()
  await expect(page.locator('#np-conj-sequence')).toHaveValue(/^[ACGT]{10}$/)
  await expect(page.locator('#np-conj-overhangs .is-selected')).toHaveCount(1)
  const handle=await page.locator('#np-conj-sequence').inputValue()
  await page.locator('#np-conj-create-handle').click()
  await expect(page.locator('#np-conj-count')).toHaveValue('1')
  await page.locator('#np-conj-apply').click()
  await page.waitForFunction(()=>!document.querySelector('#nanoparticle-conjugate-overlay') || document.querySelector('#np-conj-error')?.textContent, null, {timeout:90000})
  expect(await page.evaluate(()=>document.querySelector('#np-conj-error')?.textContent ?? '')).toBe('')
  await expect(page.locator('#nanoparticle-conjugate-overlay')).toHaveCount(0)
  const checkBinding=async()=>{
    const design=await page.evaluate(()=>window.__nadocTest.store.getState().currentDesign)
    const complement=handle.split('').reverse().map(b=>({A:'T',T:'A',C:'G',G:'C'})[b]).join('')
    expect(design.overhangs.find(o=>o.id===ids.target).sequence).toBe(complement)
    expect(design.nanoparticle_conjugations[0].surface_strands).toHaveLength(1)
    expect(design.nanoparticle_conjugations[0].surface_strands[0].bound_overhang_id).toBe(ids.target)
    expect(design.nanoparticle_connection_versions.some(v=>v.applied&&v.overhang_id===ids.target)).toBe(true)
    expect(design.feature_log.map(f=>f.op_kind)).toEqual(expect.arrayContaining(['overhang-sequence','nanoparticle-conjugate','nanoparticle-attach-overhang']))
  }
  await checkBinding()
  await page.evaluate(async file=>{
    const api=await import('/src/api/client.js')
    if(!await api.saveDesign(file))throw new Error('Save failed')
    if(!await api.loadDesign(file))throw new Error('Reopen failed')
  },path.join(process.env.NADOC_HISTORY_E2E_ROOT,'workspace','__e2e__np-generated-binding.nadoc'))
  await checkBinding()
  const proof=await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof?numerical=true',{
    headers:{'X-NADOC-Doc':doc},timeout:90000})
  expect(proof.ok()).toBe(true)
  expect((await proof.json()).status).toBe('verified')
  expect(errors).toEqual([])
})
