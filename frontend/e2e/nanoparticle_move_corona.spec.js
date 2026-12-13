import { expect, test } from '@playwright/test'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'

// Only __e2e__np-move-corona and its revision store persist; global teardown
// removes both on success/failure. No custom screenshots or saved structures.
async function snapshot(page) {
  return page.evaluate(() => {
    const t = window.__nadocTest
    const entries = t.getDesignRenderer().getBackboneEntries()
    const m = entries[0].instMesh.matrix.clone()
    return { pose:t.nanoparticles.rendered()[0].position,
      beads:entries.map(e => {
        e.instMesh.getMatrixAt(e.id,m); e.instMesh.updateWorldMatrix(true,false)
        return {key:[e.nuc.strand_id,e.nuc.bp_index,e.nuc.direction].join(':'),strand:e.nuc.strand_id,
          p:e.pos.clone().setFromMatrixPosition(m).applyMatrix4(e.instMesh.matrixWorld).toArray()}
      }), history:t.store.getState().currentDesign.feature_log.length }
  })
}
function maxDifference(a,b,ids) {
  const rows = new Map(b.beads.map(row=>[row.key,row]))
  return Math.max(...a.beads.filter(row=>ids.includes(row.strand)).map(row=>
    Math.hypot(...row.p.map((v,i)=>v-rows.get(row.key).p[i]))))
}
async function constraintsSnapshot(page,id) {
  return page.evaluate(async id=>(await import('/src/api/client.js')).getNanoparticleMotionConstraints(id),id)
}
function expectConstraintsPreserved(before,after) {
  expect(after).toHaveLength(before.length)
  for(const old of before) {
    const row=after.find(r=>r.overhang_id===old.overhang_id)
    expect(Math.abs(row.radius_nm-old.radius_nm)).toBeLessThan(3e-6)
    expect(row.root_nm).toEqual(old.root_nm)
    expect(row.root_bonds).toHaveLength(old.root_bonds.length)
    for(let i=0;i<row.root_bonds.length;i++)
      expect(Math.abs(row.root_bonds[i].length_nm-old.root_bonds[i].length_nm)).toBeLessThan(3e-6)
  }
}
test('Move/Rotate carries free corona and previews a tethered particle through Apply and Cancel', async ({page}) => {
  test.setTimeout(180000)
  const errors = trackConsoleErrors(page)
  await loadScaffoldedPart(page,{doc:'__e2e__np-move-corona',name:'np-move-corona'})
  const {id,overhang,free} = await page.evaluate(async()=>{
    const api = await import('/src/api/client.js'), t=window.__nadocTest
    const h=t.store.getState().currentDesign.helices[0]
    await api.addStrand({domains:[{helix_id:h.id,start_bp:99,end_bp:90,direction:'REVERSE'}]})
    await api.extrudeOverhang({helixId:h.id,bpIndex:90,direction:'REVERSE',isFivePrime:false,neighborRow:0,neighborCol:1,lengthBp:12})
    await api.assignScaffoldSequence('M13mp18')
    const overhang=t.store.getState().currentDesign.overhangs[0].id
    const {patchOverhang}=await import('/src/api/overhang_endpoints.js')
    await patchOverhang(overhang,{sequence:'ACGTACGTACGT'})
    const id=(await t.nanoparticles.create(20)).nanoparticle_id
    await t.nanoparticles.conjugation.apply(id,{scheme:'direct_thiol',sequence:'ACGTACGTACGT',count:3,attach_end:'5p',seed:1})
    return {id,overhang,free:t.store.getState().currentDesign.nanoparticle_conjugations[0].surface_strands.map(r=>r.strand_id)}
  })
  const baseline=await snapshot(page)
  await page.evaluate(id=>window.__nadocTest.nanoparticles.select(id),id)
  await page.locator('#canvas').focus()
  await page.keyboard.press('m')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoAttached())).toBe(true)
  await expect(page.locator('#mr-tx')).toBeEnabled()
  await page.locator('#mr-tx').fill('3'); await page.locator('#mr-tx').press('Tab')
  const preview=await snapshot(page)
  expect(preview.pose[0]-baseline.pose[0]).toBeCloseTo(3,6)
  for(const row of preview.beads.filter(row=>free.includes(row.strand))) {
    const before=baseline.beads.find(b=>b.key===row.key)
    expect(row.p[0]-before.p[0]).toBeCloseTo(3,5)
    expect(row.p.slice(1)).toEqual(before.p.slice(1))
  }
  expect(preview.history).toBe(baseline.history)
  await page.locator('#mr-rz').fill('30'); await page.locator('#mr-rz').press('Tab')
  const rotated=await snapshot(page)
  const angle=Math.PI/6
  for (const row of rotated.beads.filter(row=>free.includes(row.strand))) {
    const before=baseline.beads.find(b=>b.key===row.key).p
    const x=before[0]-baseline.pose[0], y=before[1]-baseline.pose[1]
    expect(row.p[0]).toBeCloseTo(baseline.pose[0]+3+x*Math.cos(angle)-y*Math.sin(angle),4)
    expect(row.p[1]).toBeCloseTo(baseline.pose[1]+x*Math.sin(angle)+y*Math.cos(angle),4)
  }
  await page.locator('#mr-reset-btn').click()
  expect(maxDifference(await snapshot(page),baseline,free)).toBeLessThan(1e-5)
  await page.locator('#mr-tx').fill('3'); await page.locator('#mr-tx').press('Tab')
  await page.locator('#mr-rz').fill('30'); await page.locator('#mr-rz').press('Tab')
  await page.locator('#mr-apply-btn').click()
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.store.getState().translateRotateActive)).toBe(false)
  expect(maxDifference(await snapshot(page),rotated,free)).toBeLessThan(1e-4)
  expect((await snapshot(page)).history).toBe(baseline.history+1)

  await page.evaluate(async({id,overhang})=>{
    const api=await import('/src/api/client.js')
    await api.attachNanoparticleToOverhang(id,overhang)
    window.__nadocTest.nanoparticles.select(id)
  },{id,overhang})
  const tetherBase=await snapshot(page)
  const tetherConstraints=await constraintsSnapshot(page,id)
  const bound=await page.evaluate(()=>{
    const d=window.__nadocTest.store.getState().currentDesign
    return d.nanoparticle_conjugations[0].surface_strands.find(r=>r.bound_overhang_id).strand_id
  })
  await page.locator('#canvas').focus(); await page.keyboard.press('m')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoAttached())).toBe(true)
  await expect(page.locator('#mr-tx')).toBeEnabled()
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoAttached())).toBe(true)
  await page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoSetTransform([1,2,3],[0,0,0,1]))
  const tetherPreview=await snapshot(page)
  expect(maxDifference(tetherPreview,tetherBase,free.filter(id=>id!==bound))).toBeGreaterThan(.01)
  expect(maxDifference(tetherPreview,tetherBase,[bound])).toBeGreaterThan(.01)
  expect(tetherPreview.history).toBe(tetherBase.history)
  await page.locator('#mr-cancel-btn').click()
  expect(maxDifference(await snapshot(page),tetherBase,free)).toBeLessThan(1e-4)
  // Reopen via the tool button; Cancel may retain active tool state.
  await page.evaluate(id=>window.__nadocTest.nanoparticles.select(id),id)
  if (!await page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoAttached())) {
    await page.locator('#canvas').focus(); await page.keyboard.press('m')
  }
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoAttached())).toBe(true)
  await page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoSetTransform([1,2,3],[0,0,0,1]))
  await page.locator('#mr-apply-btn').click()
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.store.getState().translateRotateActive),{timeout:60000}).toBe(false)
  const committed=await snapshot(page)
  expect(maxDifference(committed,tetherPreview,free)).toBeLessThan(1e-4)
  expect(committed.history).toBe(tetherBase.history+1)
  expectConstraintsPreserved(tetherConstraints,await constraintsSnapshot(page,id))
  expect(errors).toEqual([])
})

test('multiple rigid overhang duplexes follow NP motion and Apply preserves the complete preview', async ({page})=>{
  test.setTimeout(240000)
  const errors=trackConsoleErrors(page)
  await loadScaffoldedPart(page,{doc:'__e2e__np-move-multiple',name:'np-move-multiple'})
  const {id,bound,free}=await page.evaluate(async()=>{
    const api=await import('/src/api/client.js'),t=window.__nadocTest
    const {patchOverhang}=await import('/src/api/overhang_endpoints.js')
    const first=t.store.getState().currentDesign.helices[0]
    await api._syncFromDesignResponse(await api._request('POST','/design/helix-at-cell',{row:2,col:0,length_bp:200}))
    const second=t.store.getState().currentDesign.helices.find(h=>h.grid_pos?.[0]===2 && h.grid_pos?.[1]===0)
    for(const [h,row] of [[first,0],[second,2]]) {
      await api.addStrand({domains:[{helix_id:h.id,start_bp:99,end_bp:90,direction:'REVERSE'}]})
      await api.extrudeOverhang({helixId:h.id,bpIndex:90,direction:'REVERSE',isFivePrime:false,neighborRow:row,neighborCol:1,lengthBp:12})
    }
    await api.assignScaffoldSequence('M13mp18')
    const overhangs=t.store.getState().currentDesign.overhangs.map(o=>o.id)
    for(const oh of overhangs) await patchOverhang(oh,{sequence:'ACGTACGTACGT'})
    const id=(await t.nanoparticles.create(20)).nanoparticle_id
    await t.nanoparticles.conjugation.apply(id,{scheme:'direct_thiol',sequence:'ACGTACGTACGT',count:32,attach_end:'5p',seed:1})
    for(const oh of overhangs) await api.attachNanoparticleToOverhang(id,oh)
    const records=t.store.getState().currentDesign.nanoparticle_conjugations[0].surface_strands
    return {id,bound:records.filter(r=>r.bound_overhang_id).map(r=>r.strand_id),free:records.filter(r=>!r.bound_overhang_id).map(r=>r.strand_id)}
  })
  expect(bound).toHaveLength(2)
  const before=await snapshot(page)
  const beforeConstraints=await constraintsSnapshot(page,id)
  await page.evaluate(id=>window.__nadocTest.nanoparticles.select(id),id)
  await page.locator('#canvas').focus(); await page.keyboard.press('m')
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoAttached())).toBe(true)
  await page.locator('#mr-tether-collisions').uncheck()
  await page.evaluate(()=>window.__nadocTest.nanoparticles.gizmoSetTransform([1,2,3],[0,0,Math.sin(.1),Math.cos(.1)]))
  const preview=await snapshot(page)
  expect(maxDifference(preview,before,free)).toBeGreaterThan(.01)
  for(const strand of bound) expect(maxDifference(preview,before,[strand])).toBeGreaterThan(.001)
  expect(preview.history).toBe(before.history)
  await page.locator('#mr-apply-btn').click()
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.store.getState().translateRotateActive),{timeout:60000}).toBe(false)
  const committed=await snapshot(page)
  expect(maxDifference(committed,preview,[...free,...bound])).toBeLessThan(1e-4)
  expect(committed.history).toBe(before.history+1)
  expectConstraintsPreserved(beforeConstraints,await constraintsSnapshot(page,id))
  expect(errors).toEqual([])
})
