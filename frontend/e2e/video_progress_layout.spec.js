import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
test.use({trace:'off',launchOptions:{args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
test('Appearance local and RunPod progress stages, cancellation and layout',async({page,request})=>{
 test.setTimeout(180000)
 const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url)
 const design=JSON.parse(await readFile(source)),animation=design.animations.find(a=>a.name==='animation 1')
 let local=null,remote=null,submitted=null
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 const base={name:'animation 1',frames:3,completed_frames:0,format:'mp4',width:1280,height:720,created_at:Date.now()/1000}
 await page.setViewportSize({width:1440,height:900})
 await page.addInitScript(()=>localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false})))
 await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only check'}}))
 await page.route('**/api/library/open-part',async r=>r.fulfill({response:await request.post('/api/design/load',{headers:r.request().headers(),data:{path:source.pathname}})}))
 await page.route('**/api/video-jobs**',async r=>{
  const path=new URL(r.request().url()).pathname,method=r.request().method()
  let value={}
  if(path.endsWith('/preview'))value={ok:true,quote_id:'a'.repeat(32),checks:[],gpus:[{key:'4090',label:'RTX 4090',available:true,rate:.89,vram_gb:24,estimate:{cost:.2,planning_cost:.6,hours:.2,storage_bytes:100}}],balance:{balance:10},storage_free_bytes:1e10,live_pods:[]}
  else if(path.endsWith('/local-render')){submitted=JSON.parse(r.request().postData());value=local={...base,id:'b'.repeat(32),source:'backend',execution_target:'local',status:'queued',detail:'Queued for local rendering',render_device:'Local GPU',renderer:'dedicated',stage_plan:['trajectory','em','prepare','render','finish']}}
  else if(path.endsWith('/cancel')){if(path.includes(local?.id))local.status='cancelled';else if(remote)remote.status='cancelled'}
  else if(path==='/api/video-jobs'&&method==='POST')value=remote={...base,id:'c'.repeat(32),source:'runpod',status:'uploading',gpu:'RTX 4090',rate_usd_per_hour:.89,budget_usd:3,transfer:{done:2e6,total:10e6,bytes_per_second:1e6}}
  else if(path==='/api/video-jobs')value={jobs:[local,remote].filter(Boolean)}
  else if(path.endsWith(local?.id??'never'))value=local
  await r.fulfill({json:value})
 })
 await page.goto('/?doc=__e2e__video-progress&open=Plasmonic_test.nadoc')
 await page.waitForFunction(()=>window.__nadocTest?.animPlayer)
 await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/)
 await page.locator('#photo-tab-btn').click()
 await page.locator('#photo-lighting-enabled').check()
 await page.locator('#photo-anim-select').selectOption(animation.id)
 // Real sidebar submission; the backend worker and rental are replaced with staged receipts.
 await page.evaluate(()=>{window.__nadocTest.pauseViewerRenderingForTest();window.__photoMode.setPathTracing(true);window.__photoMode.setPathTraceExportBackend('optix')})
 await page.locator('#photo-video-format').selectOption('mp4')
 await page.locator('summary').filter({hasText:'Video frame range'}).click()
 await page.locator('[data-native-count]').fill('3')
 await page.locator('#photo-video-btn').click()
 const host=page.locator('#tab-content-photo [data-jobs]')
 const step=(job,key)=>host.locator(`[data-job="${job}"] [data-stage="${key}"]`)
 const value=async(job,key)=>Number(await step(job,key).locator('progress').getAttribute('value'))
 await expect(page.locator('#photo-video-note')).toContainText('background worker')
 expect(submitted).toMatchObject({execution:'local',renderer:'dedicated',frame_count:3,start_frame:0,format:'mp4'})
 await expect(page.locator('#photo-video-btn')).toBeEnabled()
 const L='b'.repeat(32),R='c'.repeat(32)
 // One bar per stage; trajectory and EM bars come from the job's stage plan.
 await expect(host.locator(`[data-job="${L}"] .video-job-step`)).toHaveCount(5)
 local={...local,status:'preparing',progress:{stage:'trajectory',stages:{trajectory:{done:30,total:91}}}}
 await expect(step(L,'trajectory')).toContainText('30/91')
 local={...local,progress:{stage:'em',stages:{trajectory:{done:91,total:91},em:{done:45,total:91}}}}
 await expect(step(L,'em')).toContainText('45/91')
 await expect(step(L,'trajectory')).toHaveAttribute('data-state','done')
 local={...local,progress:{stage:'prepare',partial:{frameFraction:1/3,framesStartedAt:Date.now()/1000-10}}}
 await expect(step(L,'prepare')).toContainText('1/3')
 const prepared=await value(L,'prepare');expect(prepared).toBeCloseTo(1/3)
 await expect(page.locator('#op-progress')).not.toBeVisible()
 await expect(host.locator('[data-stop]')).toBeVisible()
 // The narrative text is gone; only labels, counts and one remaining-time line.
 await expect(host).not.toContainText('EM field ready')
 await expect(host).not.toContainText('Completion estimate')
 await host.screenshot({path:'../.development-artifacts/video-progress/local-preparing.png'})
 local={...local,progress:{stage:'prepare',partial:{frameFraction:2/3,framesStartedAt:Date.now()/1000-20}}}
 await expect.poll(()=>value(L,'prepare')).toBeGreaterThan(prepared)
 local={...local,status:'rendering',completed_frames:1,measured_frame_seconds:4,progress:null}
 await expect(step(L,'render')).toContainText('1/3');await expect(step(L,'prepare')).toHaveAttribute('data-state','done')
 await expect(host.locator(`[data-job="${L}"] .video-job-eta`)).toHaveText('~1 min left')
 await host.locator(`[data-stop="${L}"]`).click()
 await expect(host).toBeHidden();await expect(page.locator('#photo-video-btn')).toBeEnabled()
 await page.locator('#photo-runpod-export-btn').click()
 const dialog=page.getByRole('dialog',{name:'Render on RunPod',exact:true})
 await expect(dialog.locator('[data-submit]')).toBeEnabled()
 await dialog.locator('[data-submit]').click();await expect(dialog).not.toBeVisible()
 await expect(host.locator(`[data-job="${R}"] .video-job-step`)).toHaveCount(3)      // setup, render, finish (no EM)
 await expect(host.locator(`[data-job="${R}"] .video-job-eta`)).toHaveText('~8 s transfer')
 const upload=await value(R,'setup')
 remote.transfer.done=8e6;await expect.poll(()=>value(R,'setup')).toBeGreaterThan(upload)
 remote={...remote,status:'installing',transfer:null,detail:'Installing renderer'}
 await expect(step(R,'setup').locator('progress')).not.toHaveAttribute('value')       // indeterminate
 remote={...remote,status:'rendering',completed_frames:1,measured_frame_seconds:8,detail:'Rendering animation frame 2'}
 await expect(step(R,'render')).toContainText('1/3');await expect(step(R,'setup')).toHaveAttribute('data-state','done')
 const bar=step(R,'render').locator('progress')
 for(const height of [900,720]){
  await page.setViewportSize({width:1440,height})
  await page.locator('#photo-settings').evaluate(el=>el.scrollTop=0)
  await expect(bar).toBeInViewport()
  const box=await host.boundingBox();expect(box.y+box.height).toBeLessThanOrEqual(height)
  expect(await host.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
  await page.screenshot({path:`../.development-artifacts/video-progress/runpod-${height}.png`})
 }
 remote={...remote,completed_frames:2,measured_frame_seconds:3}
 await expect(step(R,'render')).toContainText('2/3')
 for(const status of ['encoding','downloading','verifying','stopping']){
  remote={...remote,status,completed_frames:3}
  await expect(step(R,'finish')).toHaveAttribute('data-state','active');await expect(step(R,'render')).toHaveAttribute('data-state','done')
 }
 await host.locator('[data-stop]').click();await expect(host).toBeHidden()
 expect(errors).toEqual([])
})
