// Read-only real trajectory check. No saves, jobs or authored parts. The dedicated
// backend disables session persistence; global teardown cleans playback caches.
// Screenshots use Playwright outputPath and its failure-safe cleanup reporter.
import {test,expect} from '@playwright/test'
import {existsSync,readFileSync} from 'node:fs'
const JOB='0d96d961b549'
test('P1 local unpaired backbone follows the strand across periodic images',async({page},info)=>{
 test.skip(!existsSync(new URL(`../../workspace/md_jobs/${JOB}/job.json`,import.meta.url)),'local P1 fixture unavailable')
 test.setTimeout(180000)
 await page.goto('/?doc=__e2e__p1_wrapping')
 await page.waitForFunction(()=>!!window.__nadocTest)
 const welcome=page.locator('#welcome-screen')
 await welcome.locator('.lib-row-name',{hasText:/^2hb_1xT$/}).first().click()
 await expect(welcome).toHaveClass(/hidden/,{timeout:60000})
 await page.evaluate(()=>window.__nadocTest.setRepresentation('full'))
 await page.locator('.left-tab-btn[data-tab="dynamics"]').click()
 await page.locator('.engine-selector-btn[data-engine="namd"]').click()
 const row=page.locator(`#md-jobs-list [data-job-id="${JOB}"]`)
 await row.waitFor({state:'attached',timeout:30000});await row.evaluate(e=>e.click())
 await expect(page.locator('#md-jobs-traj-toggle')).toBeEnabled({timeout:30000})
 await page.locator('#md-jobs-traj-interval').evaluate(e=>{e.value='2126';e.dispatchEvent(new Event('change',{bubbles:true}))})
 const pending=page.waitForResponse(r=>r.url().includes(`/md/jobs/${JOB}/trajectory-bin`),{timeout:120000})
 await page.locator('#md-jobs-traj-toggle').check({force:true})
 const response=await pending;expect(response.ok()).toBeTruthy()
 const payload=await response.body(),header=JSON.parse(payload.subarray(20,20+payload.readUInt32LE(16)))
 const count=payload.readUInt32LE(8),offset=(20+payload.readUInt32LE(16)+3)&~3
 expect(count).toBeGreaterThan(2)
 await expect(page.locator('#md-jobs-traj-slider')).toHaveAttribute('max',String(count-1),{timeout:60000})
 await page.locator('#md-jobs-traj-slider').evaluate(e=>{e.value='2';e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))})
 // Model frame precedes the per-segment samples: sample 2 is raw index2126.
 const expected=header.keys.map((key,i)=>[key.join(':'),[0,1,2].map(k=>payload.readFloatLE(offset+(2*header.keys.length*12+i*12+k)*4))])
 const fixture=JSON.parse(readFileSync(new URL('../../tests/fixtures/md_p1_local_unpaired_images.json',import.meta.url),'utf8'))
 for(let i=1;i<fixture.strand_ids.length;i++){
  if(fixture.strand_ids[i]!==fixture.strand_ids[i-1])continue
  expect(Math.hypot(...expected[i][1].map((v,k)=>v-expected[i-1][1][k]))).toBeLessThan(0.85)
 }
 await expect.poll(()=>page.evaluate(async expected=>{
  const THREE=await import('/node_modules/three/build/three.module.js')
  const rows=new Map(expected),matrix=new THREE.Matrix4(),pos=new THREE.Vector3()
  let count=0,error=0
  for(const e of window.__nadocTest.getDesignRenderer().getBackboneEntries()){
   const n=e.nuc,p=rows.get(`${n.helix_id}:${n.bp_index}:${n.direction}`);if(!p)continue
   e.instMesh.getMatrixAt(e.id,matrix);pos.setFromMatrixPosition(matrix)
   error=Math.max(error,pos.distanceTo(new THREE.Vector3(...p)));count++
  }

  return count===94?error:Infinity
 },expected),{timeout:30000}).toBeLessThan(0.0001)
 await page.screenshot({path:info.outputPath('p1-frame-2126.png')})
 console.log('P1 playback: all 94 displayed backbone positions match raw frame2126 within 0.0001 nm')
})
