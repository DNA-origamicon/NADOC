import {test,expect} from '@playwright/test'
import {readFile} from 'node:fs/promises'
// No molecular documents/captures are created. Existing isolated job is retained
// until controller teardown; reporter and global teardown own browser artifacts.
test('persisted cloud job controls survive closing and reopening the app',async({page,request})=>{
 const action=process.env.NADOC_VIDEO_JOB_ACTION
 test.skip(!action,'Explicit attended cloud job validation only')
 test.setTimeout(action==='download'?300000:90000)
 const job=JSON.parse(await readFile(`${process.env.NADOC_WORKSPACE}/submitted.json`,'utf8'))
 await page.route('**/cloud-job-controls',r=>r.fulfill({contentType:'text/html',body:'<button id="anchor">Exports</button>'}))
 await page.goto('/cloud-job-controls')
 await page.evaluate(async()=>{
  const {initCloudVideo}=await import('/src/ui/cloud_video.js')
  window.cloud=initCloudVideo({anchor:document.getElementById('anchor'),getSpec:()=>{throw new Error('Open a design to submit another export.')}})
 })
 try{
  if(action==='download')await expect.poll(async()=>(await (await request.get(`/api/video-jobs/${job.id}`)).json()).status,{timeout:240000}).toBe('completed')
  await page.getByRole('button',{name:'View/Download Videos',exact:true}).click()
  if(action==='cancel'||action==='resume'){
   const response=page.waitForResponse(r=>r.url().endsWith(`/video-jobs/${job.id}/${action}`)&&r.request().method()==='POST')
   await page.locator(`.video-history [data-${action==='cancel'?'stop':'resume'}="${job.id}"]`).click()
   const result=await response;expect(result.ok(),await result.text()).toBe(true)
   if(action==='cancel')await expect.poll(async()=>(await (await request.get(`/api/video-jobs/${job.id}`)).json()).status,{timeout:60000}).toBe('cancelled')
  }else{
   const link=page.locator(`a[href="/api/video-jobs/${job.id}/download"]`);await expect(link).toBeVisible()
   const response=await request.get(`/api/video-jobs/${job.id}/download`);expect(response.ok()).toBe(true);expect(response.headers()['content-type']).toContain('video/mp4');expect((await response.body()).length).toBeGreaterThan(1000)
   const decoded=await page.evaluate(async url=>{
    const video=document.createElement('video');video.muted=true;video.src=url;document.body.append(video)
    try{
     await new Promise((resolve,reject)=>{video.onloadeddata=resolve;video.onerror=()=>reject(new Error('MP4 decode failed'))})
     const canvas=document.createElement('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight
     const ctx=canvas.getContext('2d'),hashes=[]
     for(const time of [.001,.034,.067]){
      await new Promise(resolve=>{video.onseeked=resolve;video.currentTime=time})
      ctx.drawImage(video,0,0);let hash=2166136261;const data=ctx.getImageData(0,0,canvas.width,canvas.height).data
      for(let i=0;i<data.length;i+=16)hash=Math.imul(hash^data[i],16777619)
      hashes.push(hash>>>0)
     }
     return {width:video.videoWidth,height:video.videoHeight,duration:video.duration,hashes}
    }finally{video.remove();video.removeAttribute('src');video.load()}
   },`/api/video-jobs/${job.id}/download`)
   expect(decoded.width).toBe(1920);expect(decoded.height).toBe(1080);expect(decoded.duration).toBeCloseTo(.1,2);expect(new Set(decoded.hashes).size).toBe(3)
   console.log('Decoded cloud MP4',JSON.stringify(decoded))
  }
  await page.getByRole('button',{name:'Close',exact:true}).click()
  await page.getByRole('button',{name:'View/Download Videos',exact:true}).click()
  await expect(page.locator('[data-history-list]')).toContainText('animation 1')
 }finally{await page.evaluate(()=>window.cloud?.dispose())}
})
