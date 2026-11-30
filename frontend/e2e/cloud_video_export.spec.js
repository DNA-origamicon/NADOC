import {test,expect} from '@playwright/test'
import {readFile,writeFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'

// Read-only source; saves denied, session cache disabled. Isolated workspace is
// owned by the caller until its detached job terminates. Only the paid opt-in can
// create a pod. Controller/watchdog own its teardown; ordinary runs mock rental.
// Reporter/global teardown remove browser captures and test bridge credentials.
test.use({launchOptions:{args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
test('Appearance cloud review, cancel, GPU selection and submit',async({page,request})=>{
 test.setTimeout(180000)
 expect(process.env.NADOC_WORKSPACE).toBeTruthy()
 const paid=process.env.NADOC_VIDEO_PAID_TEST==='1'
 const config=JSON.parse(await readFile(new URL('../../.development-artifacts/runpod-video-prep/experiment.json',import.meta.url),'utf8'))
 const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url),bytes=await readFile(source)
 const hash=b=>createHash('sha256').update(b).digest('hex'),before=hash(bytes)
 let submitted=null,passed=false,posts=0,cancelled=false
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 await page.setViewportSize({width:1500,height:1000})
 await page.addInitScript(appearance=>{
  localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false}))
  localStorage.setItem('nadoc.photoProfiles.v1',JSON.stringify({CloudTest:{...appearance,pathTracing:false,pathTracePreviewBackend:'webgl'}}))
  localStorage.setItem('nadoc.photoActiveProfile.v1','CloudTest')
  localStorage.setItem('nadoc.em.settings.v1',JSON.stringify({shell:'none',wavelength:520,mode:'smooth',resolution:33,minimum:3,lighting:'glow'}))
 },config.appearance)
 await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only test'}}))
 await page.route('**/api/library/open-part',async r=>{
  const response=await request.post('/api/design/load',{headers:r.request().headers(),data:{path:source.pathname}});await r.fulfill({response})
 })
 if(!paid)await page.route('**/api/video-jobs**',async r=>{
  const url=new URL(r.request().url())
  if(url.pathname.endsWith('/local')||/\/(chunk|local-progress|local-complete|settings|play|thumbnail|video|hide|download)$/.test(url.pathname))return r.continue()
  if(url.pathname.endsWith('/preview'))return r.fulfill({json:{ok:true,quote_id:'a'.repeat(32),gpus:Array.from({length:25},(_,i)=>({key:i?`GPU ${i}`:'NVIDIA GeForce RTX 4090',label:'RTX 4090',vram_gb:24,rate:.89,available:true,estimate:{hours:.1,cost:.1,planning_cost:.3,storage_bytes:10000,relative_speed:2,calibrated:true,measured_frames:4}})),checks:[],balance:{balance:10},storage_free_bytes:1e12,live_pods:[]}})
  if(url.pathname.endsWith('/cancel')){cancelled=true;return r.fulfill({json:{}})}
  if(r.request().method()==='POST'){posts++;return r.fulfill({json:{id:'b'.repeat(32),status:'queued'}})}
  const actual=await (await r.fetch()).json()
  return r.fulfill({json:{jobs:[...(actual.jobs??[]),...(posts?[{id:'b'.repeat(32),name:'animation 1',status:cancelled?'cancelled':'rendering',frames:3,completed_frames:1,format:'mp4',budget_usd:2}]:[])]}})
 })
 try{
  await page.goto('/?doc=__e2e__cloud-video&open=Plasmonic_test.nadoc')
  await page.waitForFunction(()=>window.__photoMode&&window.__nadocTest?.animPlayer)
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/)
  await page.locator('#photo-tab-btn').click()
  await page.locator('#photo-lighting-enabled').evaluate(el=>{el.checked=true;el.dispatchEvent(new Event('change'))})
  await page.waitForFunction(()=>window.__photoMode.isActive())
  await page.locator('#photo-anim-select').selectOption(config.animation_id)
  await page.evaluate(()=>{window.__nadocTest.pauseViewerRenderingForTest();window.__photoMode.setPathTracing(true)})
  if(paid){
   await page.locator('#right-tab-strip [data-tab="em"]').evaluate(el=>el.click())
   await page.locator('#em-analysis-panel [data-run]').evaluate(el=>el.click())
   await expect(page.locator('#em-analysis-panel [data-status]')).toContainText('Sampled peak',{timeout:120000})
  }
  await page.locator('#photo-runpod-export-btn').click()
  const dialog=page.getByRole('dialog',{name:'Render on RunPod',exact:true})
  await expect(dialog).toBeVisible()
  await dialog.locator('[data-cancel]').click();await expect(dialog).not.toBeVisible();expect(posts).toBe(0)
  await page.locator('#photo-runpod-export-btn').click()
  await dialog.locator('[data-start]').fill('45');await dialog.locator('[data-count]').fill('3');await dialog.locator('[data-format]').selectOption('mp4');await dialog.locator('[data-budget]').fill('2')
  await dialog.locator('[data-refresh]').click()
  await expect(dialog.locator('[data-gpu="NVIDIA GeForce RTX 4090"]')).toBeEnabled({timeout:45000})
  await expect(dialog).toContainText('Measured estimates use median frame times')
  await dialog.locator('[data-gpu="NVIDIA GeForce RTX 4090"]').click()
  await expect(dialog.locator('[data-submit]')).toBeEnabled()
  if(!paid)await expect(dialog.locator('[data-gpu="NVIDIA GeForce RTX 4090"]')).toContainText('2.00× local rendering speed')
  const response=page.waitForResponse(r=>r.url().endsWith('/api/video-jobs')&&r.request().method()==='POST')
  await dialog.locator('[data-submit]').click()
  const result=await response;expect(result.ok(),await result.text()).toBe(true);submitted=await result.json()
  if(paid)await writeFile(`${process.env.NADOC_WORKSPACE}/submitted.json`,JSON.stringify(submitted,null,2))
  await expect(dialog).not.toBeVisible()
  if(!paid){
   const jobs=page.locator('#tab-content-photo [data-jobs]')
   await expect(jobs).toContainText('1/3 frames saved')
   await expect(jobs.locator('progress')).toBeVisible()
   await jobs.locator('[data-stop]').click();await expect(jobs).toBeHidden()
   await page.locator('#photo-video-history-btn').click()
   await expect(page.locator('[data-history-list]')).toContainText('Cancelled')
   await page.locator('.video-history [data-close]').click()
   await page.locator('#photo-runpod-export-btn').click()
   const list=dialog.locator('.cloud-gpu-list');await expect(list).toBeVisible()
   expect(await list.evaluate(el=>el.scrollHeight>el.clientHeight)).toBe(true)
   const submit=await dialog.locator('[data-submit]').boundingBox()
   expect(submit.y+submit.height).toBeLessThan(1000)
   await dialog.locator('[data-cancel]').click()
  }
  if(!paid){
   await page.locator('#photo-video-format').selectOption('gif')
   await page.evaluate(()=>{
    document.getElementById('photo-video-btn').click()
    document.querySelector('.photo-export-cancel').click()
   })
   await expect(page.locator('#photo-video-note')).toHaveText('Cancelled.')
   await expect(page.locator('.photo-export-cancel')).toHaveCount(0)
   await expect(page.locator('#photo-video-btn')).toBeEnabled()
   await page.evaluate(()=>window.__photoMode.setPathTracing(false))
   await page.locator('#photo-video-format').selectOption('mp4')
   await page.locator('#photo-video-res').selectOption('720p')
   await page.locator('#photo-video-fps').fill('1')
   await page.locator('#photo-video-btn').click()
   await expect(page.locator('#photo-video-note')).toHaveText('Done.',{timeout:120000})
   await page.locator('#photo-video-history-btn').click()
   const history=page.getByRole('dialog',{name:'View/Download Videos',exact:true})
   await expect(history.locator('[data-play]')).toHaveCount(1)
   await history.locator('[data-play]').click()
   await expect.poll(()=>history.locator('video').evaluate(v=>v.readyState)).toBeGreaterThanOrEqual(2)
   expect(await history.locator('video').evaluate(v=>[v.videoWidth,v.videoHeight])).toEqual([1280,720])
   const download=history.locator('a[download]')
   expect(await download.getAttribute('download')).toMatch(/animation_1.*\.mp4$/)
   await history.locator('[data-delete]').click()
   await expect(history.locator('[data-delete-review]')).toBeVisible()
   await history.locator('[data-keep]').click()
   await expect(history.locator('[data-play]')).toHaveCount(1)
   await history.locator('[data-close]').click()

  }
  expect(errors).toEqual([]);passed=true
 }finally{
  if(paid&&submitted&&!passed)await request.post(`/api/video-jobs/${submitted.id}/cancel`)
  expect(hash(await readFile(source))).toBe(before)
 }
})
