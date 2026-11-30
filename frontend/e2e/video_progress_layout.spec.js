import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
test.use({trace:'off',launchOptions:{args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
test('Appearance local and RunPod progress stages, cancellation and layout',async({page,request})=>{
 test.setTimeout(180000)
 const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url)
 const design=JSON.parse(await readFile(source)),animation=design.animations.find(a=>a.name==='animation 1')
 let local=null,remote=null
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
  else if(path.endsWith('/dedicated'))value=local={...base,id:'b'.repeat(32),source:'dedicated',execution_target:'local',status:'preparing',render_device:'Local GPU'}
  else if(path.endsWith('/start'))value=local={...local,status:'rendering',package_ready:true}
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
 // Real sidebar/export orchestration; GPU work and rental are replaced with staged receipts.
 await page.evaluate(()=>{
  window.__nadocTest.pauseViewerRenderingForTest()
  const p=window.__nadocTest.animPlayer
  for(const key of ['play','pause','stop','seekTo','setLockFov','assertExportSampling'])p[key]=()=>{}
  p.settleFrame=async()=>true
  window.__photoMode.setPathTracing(true);window.__photoMode.setPathTraceExportBackend('optix')
  window.__photoMode.beginFrameSession=()=>({renderFrameToCanvas:()=>new Promise(r=>setTimeout(r,4000)),dispose:async()=>{}})
 })
 await page.locator('#photo-video-format').selectOption('mp4')
 await page.locator('summary').filter({hasText:'Native OptiX video range'}).click()
 await page.locator('[data-native-count]').fill('3')
 await page.locator('#photo-video-btn').click()
 const host=page.locator('#tab-content-photo [data-jobs]'),bar=host.locator('progress')
 await expect(host).toContainText('Preparing frame 2/3',{timeout:30000})
 const prepared=Number(await bar.getAttribute('value'));expect(prepared).toBeGreaterThan(0)
 await expect(page.locator('#op-progress')).not.toBeVisible()
 await expect(host.locator('[data-stop]')).toBeVisible()
 await host.screenshot({path:'../.development-artifacts/video-progress/local-preparing.png'})
 await expect(host).toContainText('Preparing frame 3/3')
 expect(Number(await bar.getAttribute('value'))).toBeGreaterThan(prepared)
 await expect.poll(()=>local.status).toBe('rendering')
 local={...local,completed_frames:1,measured_frame_seconds:4,detail:'OptiX rendering'}
 await expect(host).toContainText('1/3 frames saved');await expect(host).toContainText('4.0 s/frame average')
 await host.locator('[data-stop]').click()
 await expect(host).toBeHidden();await expect(page.locator('#photo-video-btn')).toBeEnabled()
 await page.locator('#photo-runpod-export-btn').click()
 const dialog=page.getByRole('dialog',{name:'Render on RunPod',exact:true})
 await expect(dialog.locator('[data-submit]')).toBeEnabled()
 await dialog.locator('[data-submit]').click();await expect(dialog).not.toBeVisible()
 await expect(host).toContainText('Upload');await expect(host).toContainText('Transfer ~8 s remaining')
 const upload=Number(await bar.getAttribute('value'))
 remote.transfer.done=8e6;await expect.poll(async()=>Number(await bar.getAttribute('value'))).toBeGreaterThan(upload)
 remote={...remote,status:'installing',transfer:null,detail:'Installing renderer'}
 await expect(host).toContainText('Setup')
 remote={...remote,status:'rendering',completed_frames:1,measured_frame_seconds:8,detail:'Rendering animation frame 2'}
 await expect(host).toContainText('8.0 s/frame average')
 for(const height of [900,720]){
  await page.setViewportSize({width:1440,height})
  await page.locator('#photo-settings').evaluate(el=>el.scrollTop=0)
  await expect(bar).toBeInViewport()
  const box=await host.boundingBox();expect(box.y+box.height).toBeLessThanOrEqual(height)
  expect(await host.evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true)
  await page.screenshot({path:`../.development-artifacts/video-progress/runpod-${height}.png`})
 }
 remote={...remote,completed_frames:2,measured_frame_seconds:3}
 await expect(host).toContainText('2/3 frames saved');await expect(host).toContainText('3.0 s/frame average')
 for(const [status,label] of [['encoding','Encode'],['downloading','Download'],['verifying','Verify'],['stopping','Stop pod']]){
  remote={...remote,status,completed_frames:3};await expect(host).toContainText(label)
 }
 await host.locator('[data-stop]').click();await expect(host).toBeHidden()
 expect(errors).toEqual([])
})
