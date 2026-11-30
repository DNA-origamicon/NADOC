import {test,expect} from '@playwright/test'
import {readFile,writeFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
// Opt-in, read-only real GPU proof. The Python launcher owns all worker/file cleanup.
test.use({launchOptions:{args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
test('Appearance dedicated local video: cancel, resume, reload, play and download',async({page,request})=>{
 test.skip(!process.env.NADOC_DEDICATED_SIDEBAR_TEST,'Explicit local GPU integration only')
 test.setTimeout(900000)
 page.setDefaultTimeout(30000)
 expect(process.env.NADOC_WORKSPACE).toBeTruthy()
 const config=JSON.parse(await readFile(new URL('../../.development-artifacts/dedicated-render-local/experiment.json',import.meta.url),'utf8'))
 const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url),bytes=await readFile(source)
 const hash=b=>createHash('sha256').update(b).digest('hex'),design=JSON.parse(bytes)
 expect(hash(bytes)).toBe(config.source_sha256)
 const errors=[],jobs=[],start=Date.now();let fieldCells=0
 page.on('pageerror',error=>{errors.push(error.message);console.log('PAGE_ERROR',error.stack)})
 page.on('console',message=>{if(message.type()==='error')console.log('BROWSER',message.text())})
 page.on('response',async response=>{
  if(response.url().endsWith('/api/video-jobs/dedicated')&&response.request().method()==='POST'&&response.ok())jobs.push((await response.json()).id)
 })
 await page.setViewportSize({width:1500,height:1000})
 await page.addInitScript(appearance=>{
  localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false}))
  localStorage.setItem('nadoc.photoProfiles.v1',JSON.stringify({SidebarTest:{...appearance,pathTracing:false,pathTracePreviewBackend:'webgl',pathTraceExportBackend:'optix'}}))
  localStorage.setItem('nadoc.photoActiveProfile.v1','SidebarTest')
 },config.appearance)
 await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only test'}}))
 await page.route('**/api/library/open-part',async r=>{
  const response=await request.post('/api/design/load',{headers:r.request().headers(),data:{path:source.pathname}});await r.fulfill({response})
 })
 const getJob=async id=>(await request.get(`/api/video-jobs/${id}`)).json()
 try{
  await page.goto('/?doc=__e2e__dedicated-sidebar&open=Plasmonic_test.nadoc')
  await page.waitForFunction(()=>window.__photoMode&&window.__nadocTest?.animPlayer)
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/,{timeout:60000})
  await page.locator('#photo-tab-btn').click()
  await page.locator('#photo-lighting-enabled').check()
  await page.locator('#photo-anim-select').selectOption(config.animation_id)
  // Real Smooth solver + display, same configuration as the matched-frame benchmark.
  fieldCells=await page.evaluate(async({config,particles})=>{
   const response=await fetch('/api/em-analysis/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...config.em,particles})})
   if(!response.ok)throw new Error(await response.text())
   const field=await response.json(),{createEMFieldOverlay}=await import('/src/scene/em_field.js')
   window.__sidebarTestEM=createEMFieldOverlay(window.__nadocScene)
   window.__sidebarTestEM.show(field,config.overlay);window.__photoMode.resync()
   return field.display_tetrahedra.length
  },{config,particles:design.nanoparticles.map(p=>({id:p.id,diameter_nm:p.diameter_nm,center_nm:[3,7,11].map(i=>p.pose.values[i])}))})
  await page.locator('#photo-path-tracing').check()
  await page.getByRole('dialog').filter({hasText:'EM field with GPU path tracing'}).getByRole('button',{name:'Continue',exact:true}).click()
  console.log('DEDICATED_UI_SETUP',fieldCells)
  await page.locator('#photo-video-res').selectOption('720p')
  await page.locator('#photo-video-format').selectOption('mp4')
  await page.locator('details').filter({has:page.locator('[data-native-start]')}).locator('summary').click()
  await page.locator('[data-native-start]').fill('45');await page.locator('[data-native-count]').fill('2')
  await expect(page.locator('[data-local-renderer]')).toContainText('Dedicated Native OptiX',{timeout:10000})
  // Cancel during preparation through the actual red sidebar button.
  await page.locator('#photo-video-btn').click()
  await expect(page.locator('.photo-export-cancel')).toBeVisible()
  await page.locator('.photo-export-cancel').click()
  await expect(page.locator('#photo-video-note')).toHaveText('Cancelled.',{timeout:60000})
  await expect(page.locator('.photo-export-cancel')).toHaveCount(0)
  await page.locator('#photo-video-btn').click()
  await expect.poll(()=>jobs.length,{timeout:60000}).toBeGreaterThanOrEqual(1)
  let jid
  await expect.poll(async()=>{
   jid=jobs.at(-1);const job=await getJob(jid)
   if(job.status==='failed')throw new Error(job.error)
   return job.package_ready
  },{timeout:180000,intervals:[1000]}).toBe(true)
  console.log('DEDICATED_UI_JOB',jid)
  await page.waitForFunction(()=>window.__photoMode.getPathTracingStatus().state==='exporting',{},{timeout:15000})
  const card=page.locator(`#tab-content-photo [data-job="${jid}"]`)
  await expect(card.locator('progress')).toBeVisible()
  await expect.poll(async()=>{
   const job=await getJob(jid);if(job.status==='failed')throw new Error(job.error)
   return job.completed_frames
  },{timeout:480000,intervals:[1000]}).toBe(1)
  await card.locator('[data-stop]').click()
  await expect.poll(async()=>(await getJob(jid)).status,{timeout:60000,intervals:[1000]}).toBe('cancelled')
  const cancelled=await getJob(jid);expect(cancelled.completed_frames).toBe(1)
  const checkpoint=JSON.parse(await readFile(`${process.env.NADOC_WORKSPACE}/.video_jobs/${jid}/render/report.json`,'utf8'))
  await expect(page.locator('#photo-video-btn')).toHaveText('Render locally',{timeout:10000})
  await page.locator('#photo-video-history-btn').click()
  const history=page.getByRole('dialog',{name:'View/Download Videos',exact:true})
  await history.locator(`[data-local="${jid}"]`).click()
  await expect.poll(async()=>(await getJob(jid)).status,{timeout:10000}).not.toBe('cancelled')
  await history.locator('[data-close]').click()
  // Worker ownership survives actual page teardown. Graphics are not recaptured.
  await page.reload();await page.waitForFunction(()=>window.__photoMode)
  // Session autosave is disabled in this isolated test; reopen the read-only source.
  await page.goto('/?doc=__e2e__dedicated-sidebar&open=Plasmonic_test.nadoc')
  await page.waitForFunction(()=>window.__photoMode)
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/,{timeout:60000})
  if(!await page.locator('#photo-video-history-btn').isVisible())await page.locator('#photo-tab-btn').click()
  await expect.poll(async()=>{
   const job=await getJob(jid);if(job.status==='failed')throw new Error(job.error)
   return job.status
  },{timeout:480000,intervals:[2000]}).toBe('completed')
  await page.locator('#photo-video-history-btn').click()
  await history.locator(`[data-play="${jid}"]`).click()
  await expect.poll(()=>history.locator('video').evaluate(v=>v.readyState)).toBeGreaterThanOrEqual(2)
  expect(await history.locator('video').evaluate(v=>[v.videoWidth,v.videoHeight])).toEqual([1280,720])
  await history.locator('video').evaluate(v=>v.play())
  await expect.poll(()=>history.locator('video').evaluate(v=>v.ended)).toBe(true)
  const download=page.waitForEvent('download')
  await history.locator(`[data-job="${jid}"] a[download]`).click()
  const file=await download;expect(file.suggestedFilename()).toMatch(/animation_1.*\.mp4$/)
  await file.saveAs(`${process.env.NADOC_DEDICATED_SIDEBAR_TEST}/sidebar.mp4`)
  const completed=await getJob(jid)
  const finalReport=JSON.parse(await readFile(`${process.env.NADOC_WORKSPACE}/.video_jobs/${jid}/render/report.json`,'utf8'))
  expect(finalReport.frames[0]).toEqual(checkpoint.frames[0])
  expect(completed.em_active).toBe(true)
  await writeFile(`${process.env.NADOC_DEDICATED_SIDEBAR_TEST}/result.json`,JSON.stringify({job:completed,cancelled,fieldCells,wall_seconds:(Date.now()-start)/1000,source_sha256:hash(bytes),errors},null,2))
  expect(completed.completed_frames).toBe(2);expect(errors).toEqual([])
 }finally{
  for(const jid of jobs)await request.post(`/api/video-jobs/${jid}/cancel`).catch(()=>{})
  expect(hash(await readFile(source))).toBe(hash(bytes))
 }
})

test('video library remains accessible with Appearance off after reload',async({page,request})=>{
 test.skip(!process.env.NADOC_DEDICATED_SIDEBAR_TEST,'Isolated local integration only')
 test.setTimeout(120000);page.setDefaultTimeout(30000)
 const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url)
 const movie=await readFile(new URL('../../.development-artifacts/dedicated-render-local/benchmark-native/video.mp4',import.meta.url))
 const created=await request.post('/api/video-jobs/local',{data:{name:'Native library check',design_name:'Plasmonic_test',format:'mp4',width:1920,height:1080,fps:30,frames:3,render_backend:'optix-dedicated',render_device:'Local NVIDIA'}})
 expect(created.ok()).toBe(true);const jid=(await created.json()).id
 for(let offset=0;offset<movie.length;offset+=4*1024*1024)expect((await request.put(`/api/video-jobs/${jid}/chunk?offset=${offset}`,{data:movie.subarray(offset,offset+4*1024*1024)})).ok()).toBe(true)
 expect((await request.post(`/api/video-jobs/${jid}/local-complete`,{data:{frame_timings:{}}})).ok()).toBe(true)
 await page.addInitScript(()=>localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false})))
 await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only test'}}))
 await page.route('**/api/library/open-part',async r=>{
  const response=await request.post('/api/design/load',{headers:r.request().headers(),data:{path:source.pathname}});await r.fulfill({response})
 })
 for(let pass=0;pass<2;pass++){
  await page.goto('/?doc=__e2e__dedicated-library&open=Plasmonic_test.nadoc')
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/,{timeout:60000})
  await expect(page.locator('#photo-video-history-btn')).toHaveCount(1)
  if(!await page.locator('#photo-video-history-btn').isVisible())await page.locator('#photo-tab-btn').click()
  await expect(page.locator('#photo-lighting-enabled')).not.toBeChecked()
  await expect(page.locator('#photo-video-history-btn')).toBeEnabled()
  await page.locator('#photo-video-history-btn').click()
  const history=page.getByRole('dialog',{name:'View/Download Videos',exact:true})
  await history.locator(`[data-play="${jid}"]`).click()
  await expect.poll(()=>history.locator('video').evaluate(v=>v.readyState)).toBeGreaterThanOrEqual(2)
  await history.locator('video').evaluate(v=>v.play())
  await expect.poll(()=>history.locator('video').evaluate(v=>v.ended)).toBe(true)
  await history.locator('[data-close]').click()
 }
})
