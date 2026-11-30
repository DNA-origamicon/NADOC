import {test,expect} from '@playwright/test'
import {readFile,mkdir,writeFile,appendFile,rename} from 'node:fs/promises'
import {createHash} from 'node:crypto'

// Opt-in read-only camera-animation experiment. Remote URL must be an SSH tunnel.
test.use({launchOptions:{args:process.env.NADOC_VIDEO_BROWSER_ARGS ? JSON.parse(process.env.NADOC_VIDEO_BROWSER_ARGS) : ['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
test('dedicated renderer package and matched Appearance baseline',async({page,request})=>{
  test.skip(!process.env.NADOC_VIDEO_EXPERIMENT,'Explicit GPU experiment only')
  test.setTimeout(1200000)
  expect(process.env.NADOC_WORKSPACE,'An isolated temporary workspace is required').toBeTruthy()
  const config=JSON.parse(await readFile(process.env.NADOC_VIDEO_EXPERIMENT,'utf8'))
  expect(config.appearance?.pathTraceSamples,'Capture current Appearance settings first').toBeGreaterThan(0)
  config.capture_only=process.env.NADOC_VIDEO_CAPTURE_ONLY==='1'
  const count=config.frame_count??3
  const width=config.width??960,height=config.height??540
  expect(Number.isInteger(width)&&Number.isInteger(height)&&width>0&&height>0).toBeTruthy()
  const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url)
  const hash=b=>createHash('sha256').update(b).digest('hex')
  const bytes=await readFile(source),sourceHash=hash(bytes),design=JSON.parse(bytes)
  expect(sourceHash).toBe(config.source_sha256)
  const animation=design.animations.find(a=>a.id===config.animation_id)
  expect(animation?.name).toBe('animation 1')
  expect(design.annotations??[],'Dedicated benchmark requires no unimplemented annotations').toHaveLength(0)
  expect(design.zoom_volumes??[],'Dedicated benchmark requires no unimplemented zoom insets').toHaveLength(0)
  const output=process.env.NADOC_VIDEO_OUTPUT
  expect(output,'Use a new explicitly selected evidence directory').toBeTruthy()
  await mkdir(output,{recursive:false})
  const remote=process.env.NADOC_OPTIX_TUNNEL
  if(remote){const u=new URL(remote);expect(['127.0.0.1','localhost','[::1]']).toContain(u.hostname);expect(u.protocol).toBe('http:')}
  const endpoint=remote??'http://127.0.0.1:8002'
  const transfers=[],leases=new Set(),requests=[],posts=[],assets={},cellAssets=new Map()
  await mkdir(`${output}/assets`)
  async function asset(bytes){
    const id=hash(bytes),name=`assets/${id}`
    if(!assets[name]){await writeFile(`${output}/${name}`,bytes);assets[name]=id}
    return name
  }
  await page.exposeFunction('saveDedicatedPost',async text=>{
    const post=JSON.parse(text)
    post.depth=await asset(Buffer.from(post.depth,'base64'))
    post.cells=await Promise.all(post.cells.map(async cell=>{
      if(cell.arrays){
        const files={}
        for(const [key,value] of Object.entries(cell.arrays))files[key]=await asset(Buffer.from(value,'base64'))
        cellAssets.set(cell.id,files)
      }
      if(!cellAssets.has(cell.id))throw new Error('Missing captured EM endpoint')
      return cellAssets.get(cell.id)
    }))
    post.shaders=await asset(Buffer.from(JSON.stringify(post.shaders)))
    posts.push(post)
    await writeFile(`${output}/post-${String(post.index).padStart(6,'0')}.json`,JSON.stringify(post))
  })
  await page.exposeFunction('saveDedicatedRequest',async text=>{
    const name=`request-${String(requests.length).padStart(6,'0')}.json`
    await writeFile(`${output}/${name}`,text);assets[name]=hash(text);requests.push(name)
  })
  page.on('console',message=>{if(message.text().startsWith('VIDEO_FRAME'))console.log(message.text())})
  await page.route('**/api/render/optix/**',async route=>{
    const req=route.request(),url=new URL(req.url()),start=performance.now()
    if(url.pathname.endsWith('/upload')){
      const offset=Number(req.headers()['x-nadoc-upload-offset'])
      if(offset===0)await writeFile(`${output}/pending-request.json`,req.postDataBuffer())
      else await appendFile(`${output}/pending-request.json`,req.postDataBuffer())
    }
    if(url.pathname.endsWith('/frame')){
      const name=`request-${String(requests.length).padStart(6,'0')}.json`
      if(req.headers()['x-nadoc-upload-bytes'])await rename(`${output}/pending-request.json`,`${output}/${name}`)
      else await writeFile(`${output}/${name}`,req.postDataBuffer())
      assets[name]=hash(await readFile(`${output}/${name}`));requests.push(name)
    }
    const response=await request.fetch(`${endpoint}${url.pathname}${url.search}`,{
      method:req.method(),headers:req.headers(),data:req.postDataBuffer()??undefined,timeout:1000000})
    const body=await response.body()
    if(url.pathname.endsWith('/session')&&req.method()==='POST'&&response.ok())leases.add(JSON.parse(body).id)
    if(!url.pathname.endsWith('/progress'))transfers.push({path:url.pathname,method:req.method(),status:response.status(),
      wall_ms:performance.now()-start,upload_bytes:req.postDataBuffer()?.length??0,download_bytes:body.length,
      stats:JSON.parse(response.headers()['x-nadoc-render-stats']??'null')})
    await route.fulfill({response,body})
    await response.dispose()
  })
  await page.addInitScript(appearance=>{
    localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false}))
    localStorage.setItem('nadoc.photoProfiles.v1',JSON.stringify({Experiment:{...appearance,pathTracing:false,pathTracePreviewBackend:'webgl'}}))
    localStorage.setItem('nadoc.photoActiveProfile.v1','Experiment')
  },config.appearance)
  await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only experiment'}}))
  await page.route('**/api/library/open-part',async route=>{
    const response=await request.post('/api/design/load',{headers:route.request().headers(),data:{path:source.pathname}})
    await route.fulfill({response})
  })
  await page.exposeFunction('saveVideoExperiment',async(name,base64)=>{
    if(!/^(clip.webm|frame-\d+.png)$/.test(name))throw new Error('Unexpected evidence filename')
    if(!config.capture_only)await writeFile(`${output}/${name}`,Buffer.from(base64,'base64'))
  })
  try{
    await page.goto('/?doc=__e2e__runpod-video&open=Plasmonic_test.nadoc')
    await page.waitForFunction(()=>window.__photoMode&&window.__nadocTest?.animPlayer,{},{timeout:60000})
    await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/,{timeout:60000})
    await page.locator('#photo-lighting-enabled').evaluate(el=>{el.checked=true;el.dispatchEvent(new Event('change'))})
    await page.waitForFunction(()=>window.__photoMode.isActive())
    const result=await page.evaluate(async({config,animation,particles,width,height,count})=>{
      const mode=window.__photoMode,scene=window.__nadocScene,player=window.__nadocTest.animPlayer
      const gl=document.getElementById('canvas').getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info')
      const browser_gpu=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
      if(/swiftshader|llvmpipe|software|unknown/i.test(browser_gpu))throw new Error('Hardware browser graphics required')
      const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
      const {encodeVideo}=await import('/src/scene/encode_video.js')
      const overlay=createEMFieldOverlay(scene),rows=[]
      let session
      const start=performance.now()
      try{
        const response=await fetch('/api/em-analysis/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...config.em,particles})})
        if(!response.ok)throw new Error(await response.text())
        const field=await response.json(),solve_ms=performance.now()-start
        overlay.show(field,config.overlay);mode.resync()
        mode.setPathTraceExportBackend('optix');mode.setPathTracing(true)
        // Avoid spending background preview samples while the export owns tracing.
        window.__nadocTest.pauseViewerRenderingForTest()
        await player.play(animation);player.pause();player.setLockFov(true)
        const {createDedicatedCapture}=await import('/src/scene/photo_renderer/dedicated_capture.js')
        const {nativeJSONBlob}=await import('/src/scene/photo_renderer/path_trace_native_upload.js')
        session=mode.beginFrameSession(width,height,{followMotion:true,profile:true,
          packageRequest:config.capture_only?async value=>window.saveDedicatedRequest(await (await nativeJSONBlob(value)).text()):undefined,
          captureTile:createDedicatedCapture(async value=>window.saveDedicatedPost(await (await nativeJSONBlob(value)).text()))})
        const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height
        const ctx=canvas.getContext('2d'),exportStart=performance.now()
        const blob=await encodeVideo({format:'webm',canvas,fps:animation.fps,totalDur:count/animation.fps,
          renderFrame:async time=>{
            const index=Math.round(time*animation.fps),animationTime=config.start_frame/animation.fps+time
            const t=performance.now();player.seekTo(animationTime)
            if(await player.settleFrame()===false)throw new Error('Animation failed to settle')
            await session.settleOverlays?.()
            const frame=await session.renderFrameToCanvas()
            ctx.clearRect(0,0,width,height);ctx.drawImage(frame,0,0)
            const row={index,animationTime,frame_ms:performance.now()-t,diagnostics:session.getDiagnostics()}
            if(row.diagnostics.reused)throw new Error('Identical cached frame invalidates moving-frame benchmark')
            rows.push(row)
            console.log('VIDEO_FRAME',JSON.stringify(row))
            await window.saveVideoExperiment(`frame-${index}.png`,canvas.toDataURL('image/png').split(',')[1])
          }})
        const export_ms=performance.now()-exportStart
        const encoded=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(blob)})
        await window.saveVideoExperiment('clip.webm',encoded)
        return {browser_gpu,settings:mode.getSettings(),solve_ms,export_ms,rows,video_bytes:blob.size,
          field_samples:field.intensity.length,field_cells:field.display_tetrahedra.length}
      }finally{await session?.dispose();player.setLockFov(false);player.stop();overlay.dispose();mode.setPathTracing(false);mode.deactivate()}
    },{config,animation,width,height,count,particles:design.nanoparticles.map(p=>({id:p.id,diameter_nm:p.diameter_nm,center_nm:[3,7,11].map(i=>p.pose.values[i])}))})
    expect(result.rows).toHaveLength(count)
    expect(posts.length).toBe(requests.length)
    const tilesPerFrame=posts.length/count
    const manifest={format:'nadoc-dedicated-video-v1',width,height,fps:animation.fps,
      source_sha256:sourceHash,animation_id:animation.id,config,
      frames:Array.from({length:count},(_,i)=>({index:config.start_frame+i,
        tiles:posts.slice(i*tilesPerFrame,(i+1)*tilesPerFrame).map((post,j)=>({request:requests[i*tilesPerFrame+j],post}))})),assets}
    await writeFile(`${output}/manifest.json`,JSON.stringify(manifest,null,2))
    await writeFile(`${output}/report.json`,JSON.stringify({source_sha256:sourceHash,config_sha256:hash(JSON.stringify(config)),package_only:config.capture_only,target:process.env.NADOC_VIDEO_LOCATION==='runpod'?'runpod-full':remote?'runpod-hybrid':'local',width,height,config,...result,transfers},null,2))
  }finally{
    await writeFile(`${output}/capture-checkpoint.json`,JSON.stringify({requests,posts,assets,config}))
    for(const id of leases)await request.delete(`${endpoint}/api/render/optix/${id}`,{timeout:30000}).catch(()=>{})
    await writeFile(`${output}/transfers.json`,JSON.stringify(transfers,null,2))
    expect(hash(await readFile(source))).toBe(sourceHash)
  }
})
