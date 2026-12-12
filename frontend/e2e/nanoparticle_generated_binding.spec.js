import path from 'node:path'
import { expect, test } from '@playwright/test'

// Only public recorded authoring operations. The isolated launcher owns all
// __e2e__ documents, project stores, caches and browser output and removes its
// entire temporary root in finally, including on failure. No source-file edits.
test('manager Apply creates unbound conjugate strands without moving the nanoparticle after reopen',async({page,request})=>{
  test.setTimeout(180000)
  const doc='__e2e__history-bend', errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  const headers={'X-NADOC-Doc':doc}, base='http://127.0.0.1:8004/api'
  expect((await request.post(`${base}/__e2e__/history/seed/asset-empty`,{headers})).ok()).toBe(true)
  expect((await request.post(`${base}/design/helix-at-cell`,{headers,data:{row:0,col:0,length_bp:200}})).ok()).toBe(true)
  const {design:source}=await (await request.get(`${base}/design`,{headers})).json()
  expect((await request.post(`${base}/design/scaffold-domain-paint`,{headers,data:{helix_id:source.helices[0].id,lo_bp:0,hi_bp:199}})).ok()).toBe(true)
  await page.goto(`/?doc=${doc}&readiness=simulation`)
  await page.waitForFunction(()=>window.__nadocTest?.store.getState().currentDesign?.helices.length>0)
  await expect(page).not.toHaveURL(/readiness=/)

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
    return {particle,target:target.id,originalParticle:structuredClone(t.store.getState().currentDesign.nanoparticles.find(p=>p.id===particle)),featureCount:t.store.getState().currentDesign.feature_log.length}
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
  const checkConjugation=async()=>{
    const design=await page.evaluate(()=>window.__nadocTest.store.getState().currentDesign)
    expect(design.overhangs.find(o=>o.id===ids.target).sequence).toBeFalsy()
    expect(design.nanoparticles.find(p=>p.id===ids.particle)).toEqual(ids.originalParticle)
    expect(design.nanoparticle_conjugations[0].surface_strands).toHaveLength(1)
    expect(design.nanoparticle_conjugations[0].surface_strands[0].bound_overhang_id).toBeFalsy()
    expect(design.nanoparticle_connection_versions ?? []).toHaveLength(0)
    expect(design.feature_log.slice(ids.featureCount).map(f=>f.op_kind)).toEqual(['nanoparticle-conjugate'])
    expect(design.nanoparticle_conjugations[0].sequence).toBe(handle)
  }
  await checkConjugation()
  await page.evaluate(async file=>{
    const api=await import('/src/api/client.js')
    if(!await api.saveDesign(file))throw new Error('Save failed')
    if(!await api.loadDesign(file))throw new Error('Reopen failed')
  },path.join(process.env.NADOC_HISTORY_E2E_ROOT,'workspace','__e2e__np-generated-binding.nadoc'))
  await checkConjugation()
  const proof=await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof?numerical=true',{
    headers:{'X-NADOC-Doc':doc},timeout:90000})
  expect(proof.ok()).toBe(true)
  expect((await proof.json()).status).toBe('verified')
  expect(errors).toEqual([])
})
