import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
// Explicit isolated recovery fixture: no molecular authoring. Its checkpoints/job
// are retained as validation evidence until the local owner finishes. Reporter
// and global teardown remove browser captures and test bridge credentials.
test('budget checkpoint finishes locally through the cloud jobs dialog',async({page,request})=>{
 test.skip(process.env.NADOC_VIDEO_RECOVERY_TEST!=='1','Requires prepared isolated recovery fixture')
 test.setTimeout(180000)
 const fixture=JSON.parse(await readFile(`${process.env.NADOC_WORKSPACE}/recovery-fixture.json`,'utf8'))
 await page.route('**/recovery-controls',r=>r.fulfill({contentType:'text/html',body:'<button id="anchor">Exports</button>'}))
 await page.goto('/recovery-controls')
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 await page.evaluate(async()=>{
  const {initCloudVideo}=await import('/src/ui/cloud_video.js')
  window.cloud=initCloudVideo({anchor:document.getElementById('anchor'),getSpec:()=>{throw new Error('Open a design to submit a new job')}})
 })
 let completed=false
 try{
  await page.getByRole('button',{name:'View/Download Videos',exact:true}).click()
  await expect(page.locator('[data-history-list]')).toContainText('Budget reached')
  await expect(page.locator('[data-history-list]')).toContainText('1/3 frames saved')
  const response=page.waitForResponse(r=>r.url().endsWith('/finish-local')&&r.request().method()==='POST')
  await page.locator(`.video-history [data-local="${fixture.id}"]`).click()
  const result=await response;expect(result.ok(),await result.text()).toBe(true)
  await expect.poll(async()=>{
   const j=await (await request.get(`/api/video-jobs/${fixture.id}`)).json()
   if(j.status==='failed')throw new Error(j.error)
   return j.status
  },{timeout:150000}).toBe('completed')
  completed=true
  const j=await (await request.get(`/api/video-jobs/${fixture.id}`)).json()
  expect(j.execution_target).toBe('local');expect(j.spent_usd).toBe(fixture.spent_usd)
  expect(Object.keys(j.frame_timings).sort()).toEqual(['1','2'])
  expect(j.completed_frames).toBe(3);expect(j.progress.probe.streams[0]).toMatchObject({width:fixture.width??320,height:fixture.height??180,nb_read_frames:'3'})
  const video=await request.get(`/api/video-jobs/${fixture.id}/download`);expect(video.ok()).toBe(true)
  expect((await video.body()).length).toBeGreaterThan(1000)
  await expect(page.locator(`[href="/api/video-jobs/${fixture.id}/download"]`)).toBeVisible()
  expect(errors).toEqual([])
 }finally{
  if(!completed){await request.post(`/api/video-jobs/${fixture.id}/cancel`);await expect.poll(async()=>(await (await request.get(`/api/video-jobs/${fixture.id}`)).json()).status,{timeout:20000}).toMatch(/cancelled|failed|completed/)}
  await page.evaluate(()=>window.cloud?.dispose())
 }
})
