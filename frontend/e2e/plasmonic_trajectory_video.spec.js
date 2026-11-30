import {test,expect} from '@playwright/test'
import {readFile,writeFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
// Explicit read-only regression with existing simulation data. Launcher isolates all writes.
// Full traces retain multi-gigabyte uploads; compact assertions/logs are sufficient.
test.use({trace:'off',launchOptions:{args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
test('Plasmonic animation 1 trajectory playback and dedicated export',async({page,request})=>{
 test.skip(!process.env.NADOC_TRAJECTORY_VIDEO_TEST,'Existing local simulation integration only')
 test.setTimeout(3600000)
 const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url),bytes=await readFile(source)
 const design=JSON.parse(bytes),animation=design.animations.find(a=>a.name==='animation 1'),errors=[],network=[],jobs=[]
 const hash=b=>createHash('sha256').update(b).digest('hex')
 page.on('pageerror',e=>{errors.push(e.message);console.log('PAGE_ERROR',e.stack)})
 page.on('console',m=>{if(m.type()==='error'||m.text().startsWith('TRAJECTORY'))console.log(m.text())})
 page.on('response',async r=>{if(r.url().endsWith('/api/video-jobs/dedicated')&&r.request().method()==='POST'&&r.ok())jobs.push((await r.json()).id)})
 await page.addInitScript(()=>localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false})))
 await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only test'}}))
 await page.route('**/api/library/open-part',async r=>{
  const response=await request.post('/api/design/load',{headers:r.request().headers(),data:{path:source.pathname}})
  await r.fulfill({response})
 })
 try{
  await page.goto('/?doc=__e2e__trajectory-video&open=Plasmonic_test.nadoc')
  await page.waitForFunction(()=>window.__nadocTest?.animPlayer)
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/,{timeout:60000})
  // The launcher exposes the existing archived job for GETs in the isolated backend.
  // Avoid Playwright interception of every large native upload during export.
  await page.evaluate(()=>{
   const original=window.fetch
   window.fetch=(input,options)=>{
    const url=typeof input==='string'?input:input.url,method=options?.method??input?.method??'GET'
    if(url.includes('/api/design/save')||(url.includes('/api/oxdna/')&&method!=='GET'))
     return Promise.reject(new Error('Read-only trajectory validation'))
    return original(input,options)
   }
  })
  await page.unrouteAll({behavior:'wait'})
  await page.waitForFunction(()=>Object.keys(window.__nadocTest.getResidueArrangements()).length>4000,null,{timeout:60000})
  const result=await page.evaluate(async animation=>{
   const player=window.__nadocTest.animPlayer
   const positions=()=>window.__nadocTest.nanoparticles.rendered().map(p=>p.position)
   const initial=positions()
   const beads=()=>Object.fromEntries(Object.entries(window.__nadocTest.getResidueArrangements()).map(([key,value])=>[key,value.bead]))
   const initialBeads=beads(),result={rows:[],initial}
   try{
    await player.play(animation);player.pause()
    console.log('TRAJECTORY_PREPARED',player.getTotalDuration())
    const rows=result.rows
    for(const time of [0,7.9,8,9,10,11,12,13]){
     player.seekTo(time);const ok=await player.settleFrame()
     rows.push({time,ok,positions:positions()});console.log('TRAJECTORY_FRAME',time,ok)
    }
    return result
   }catch(e){return {error:e.message,stack:e.stack}}
   finally{
    player.stop()
    const restored=beads()
    result.restoreDelta=Math.max(...Object.entries(initialBeads).flatMap(([key,point])=>point.map((v,i)=>Math.abs(v-(restored[key]?.[i]??Infinity)))))
   }
  },animation)
  console.log('TRAJECTORY_RESULT',JSON.stringify(result))
  await writeFile(new URL('../../.development-artifacts/trajectory-video/repro.json',import.meta.url),JSON.stringify({source:hash(bytes),result,network,errors},null,2))
  expect(result.error).toBeUndefined();expect(errors).toEqual([])
  expect(result.rows[0].positions).toEqual(result.initial)
  expect(result.restoreDelta).toBeLessThan(.0001)
  expect(result.rows.find(r=>r.time===9).positions).not.toEqual(result.rows.find(r=>r.time===12).positions)
  // Ordinary live playback, not just seeks: reach the end without an error/stall.
  await page.evaluate(async animation=>{await window.__nadocTest.animPlayer.play(animation)},animation)
  await page.waitForFunction(()=>!window.__nadocTest.animPlayer.isPlaying(),null,{timeout:120000})
  expect(await page.evaluate(()=>window.__nadocTest.animPlayer.getCurrentTime())).toBeCloseTo(13,1)
  if(process.env.NADOC_TRAJECTORY_NATIVE_TEST){
   await page.locator('#photo-tab-btn').click()
   await page.locator('#photo-lighting-enabled').check()
   await page.locator('#photo-anim-select').selectOption(animation.id)
   await page.evaluate(()=>{
    const mode=window.__photoMode
    mode.setPathTraceExportBackend('optix');mode.setPathTraceSamples(1);mode.setPathTracing(true)
   })
   await page.locator('#photo-video-res').selectOption('720p')
   await page.locator('#photo-video-format').selectOption('mp4')
   await page.locator('#photo-video-fps').fill('30')
   await expect(page.locator('[data-local-renderer]')).toContainText('Dedicated Native OptiX')
   await page.evaluate(()=>{
    const node=document.getElementById('photo-video-note');let last=0
    new MutationObserver(()=>{
     const match=node.textContent.match(/Preparing frame (\d+)\/(\d+)/)
     if(match&&Number(match[1])>=last+30){last=Number(match[1]);console.log('TRAJECTORY_PACKAGE',match[1],match[2])}
    }).observe(node,{childList:true,subtree:true,characterData:true})
   })
   await page.locator('#photo-video-btn').click()
   await expect.poll(()=>jobs.length,{timeout:30000}).toBe(1)
   const id=jobs[0];let job,last=''
   await expect.poll(async()=>{
    job=await (await request.get(`/api/video-jobs/${id}`)).json()
    const status=`${job.status} ${job.completed_frames}/${job.frames}`
    if(status!==last){console.log('TRAJECTORY_NATIVE',status,job.detail);last=status}
    if(job.status==='failed'||job.status==='cancelled')throw new Error(job.error??job.detail)
    return job.status
   },{timeout:3300000,intervals:[5000]}).toBe('completed')
   expect(job.frames).toBe(390);expect(job.completed_frames).toBe(390)
   expect(job.source).toBe('dedicated')
   await page.locator('#photo-video-history-btn').click()
   const history=page.getByRole('dialog',{name:'View/Download Videos',exact:true})
   await history.locator(`[data-play="${id}"]`).click()
   await expect.poll(()=>history.locator('video').evaluate(v=>v.readyState)).toBeGreaterThanOrEqual(2)
   expect(await history.locator('video').evaluate(v=>[v.videoWidth,v.videoHeight])).toEqual([1280,720])
   expect(await history.locator('video').evaluate(v=>v.duration)).toBeCloseTo(13,1)
   await writeFile(new URL('../../.development-artifacts/trajectory-video/completed.json',import.meta.url),JSON.stringify(job,null,2))
  }
  expect(errors).toEqual([])
 }finally{
  for(const id of jobs)await request.post(`/api/video-jobs/${id}/cancel`).catch(()=>{})
  await page.evaluate(()=>window.__nadocTest?.animPlayer.stop()).catch(()=>{})
  expect(hash(await readFile(source))).toBe(hash(bytes))
 }
})
