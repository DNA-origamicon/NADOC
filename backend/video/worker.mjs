/** Bounded one-frame capture, durable PNG checkpoints, disk-based video encoding. */
import {readFile,writeFile,mkdir,rename,access,appendFile,readdir,copyFile,link} from 'node:fs/promises'
import {spawn} from 'node:child_process'
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {createReadStream} from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {chromium} from '../../frontend/node_modules/playwright/index.mjs'
import {requireFreePorts,requireRunning,retainedFrameOffset} from './worker_startup.mjs'
const directory=resolve(process.argv[2]),spec=JSON.parse(await readFile(`${directory}/input.json`,'utf8'))
// Compact dependencies contain no symlinks or original trajectory files.
if (await access(`${directory}/trajectory.tar.gz`).then(() => true, error => {if (error.code === 'ENOENT') return false; throw error})) {
  await promisify(execFile)('.venv/bin/python', ['-c', 'from backend.video.compact_trajectory import unpack; import sys; unpack(sys.argv[1],sys.argv[2])', `${directory}/trajectory.tar.gz`, `${directory}/workspace`])
}
const children=[];let browser,complete=0
const local=process.env.NADOC_VIDEO_LOCAL==='1', apiPort=process.env.NADOC_VIDEO_API_PORT||'8002', uiPort=process.env.NADOC_VIDEO_UI_PORT||'5175'
const profiling=process.env.NADOC_VIDEO_PROFILE==='1'
// Cloud renders consume committed frames immediately; local exports retain the
// opt-in used for serial/streaming comparisons.
const streaming=!local||process.env.NADOC_VIDEO_STREAMING==='1'
const frameTimings={}
let receiptQueue=Promise.resolve()
const atomic=async(name,data)=>{await writeFile(`${directory}/${name}.tmp`,JSON.stringify(data));await rename(`${directory}/${name}.tmp`,`${directory}/${name}`)}
// Per-stage progress for the job card (trajectory / em / prepare): {done,total}.
const stageState={};let currentStage=null
const noteStage=stage=>{if(stage?.key){stageState[stage.key]={done:stage.done??0,total:stage.total??0};currentStage=stage.key}}
const receipt=(status,extra={})=>{const data={status,streaming,completed_frames:complete,frames:spec.frame_count,frame_timings:{...frameTimings},updated_at:Date.now()/1000,stage:currentStage,stages:{...stageState},...extra};receiptQueue=receiptQueue.then(()=>atomic('progress.json',data));return receiptQueue}
const start=(cmd,args,options={})=>{const p=spawn(cmd,args,{stdio:'inherit',...options});p.on('error',error=>{p.startupError=error});children.push(p);return p}
const wait=p=>new Promise((resolve,reject)=>{p.on('error',reject);p.on('exit',code=>code===0?resolve():reject(new Error(`Process failed (${code})`)))})
const exists=async path=>{try{await access(path);return true}catch{return false}}
// ── Dedicated native renderer (backend local exports) ─────────────────────────
// The headless page prepares the graphics package against this worker's private
// API, which owns one nested source='dedicated' job and launches the compiled
// renderer. A package retained from an interrupted attempt resumes directly.
const innerRoot=()=>`${directory}/workspace/.video_jobs`
const innerApi=async(path,options={})=>{
  const response=await fetch(`http://127.0.0.1:${apiPort}/api/video-jobs${path}`,options)
  const value=await response.json().catch(()=>({}))
  if(!response.ok)throw new Error(typeof value.detail==='string'?value.detail:`Native renderer request failed (${response.status})`)
  return value
}
const readInner=async id=>JSON.parse(await readFile(`${innerRoot()}/${id}/job.json`,'utf8'))
async function retainedInner(){
  let names=[];try{names=await readdir(innerRoot())}catch{return null}
  const candidates=[]
  for(const name of names){
    try{const job=await readInner(name);if(job.package_ready&&job.status!=='completed'&&await exists(`${innerRoot()}/${name}/package/manifest.json`))candidates.push(job.id)}catch{}
  }
  if(candidates.length>1)throw new Error('Multiple retained native packages; cannot safely select a scene to resume')
  return candidates[0]??null
}
const INNER_STAGES={queued:'starting',starting:'starting',rendering:'rendering',encoding:'encoding',verifying:'verifying'}
let nativeOwnsProgress=false,partialFrame=-1,partialMax=0
// Frames already saved in frames/ (a resumed or cloud-recovered job) are not
// rendered again: the nested job renders the remainder starting at this offset.
let frameOffset=0
const pad=i=>String(i).padStart(6,'0')
/** Hard-link finished native frames into frames/<index>.png: the checkpoint
 *  layout the cloud controller downloads and the common encoder reads. */
async function mirrorInner(id,count){
  for(let o=0;o<count;o++){
    const target=`${directory}/frames/${pad(frameOffset+o)}.png`
    if(await exists(target))continue
    const source=`${innerRoot()}/${id}/render/frame-${pad(o)}.png`
    try{await link(source,target+'.tmp')}catch{await copyFile(source,target+'.tmp')}
    await rename(target+'.tmp',target)
  }
}
/** One poll: list (reconciles a dead native owner), then mirror the receipt. */
async function pollInner(id){
  await innerApi('')
  const job=await readInner(id)
  if(['failed','cancelled'].includes(job.status))throw new Error(job.error||job.detail||'Native rendering stopped')
  if(job.package_ready&&(INNER_STAGES[job.status]||job.status==='completed')){
    if(!streaming&&!nativeOwnsProgress&&stageState.prepare)stageState.prepare.done=stageState.prepare.total
    nativeOwnsProgress=true;currentStage='render'
    if(streaming)stageState.prepare={done:job.prepared_frames??0,total:job.frames}
    await mirrorInner(id,job.completed_frames??0)
    complete=frameOffset+(job.completed_frames??0)
    // Native sub-stages (meshes, acceleration, samples) restart their own
    // fraction; keep the displayed in-frame fraction monotonic per frame.
    const raw=Number(job.progress?.partial?.frameFraction)||0
    if(complete!==partialFrame){partialFrame=complete;partialMax=0}
    partialMax=Math.max(partialMax,Math.min(1,raw))
    for(const [k,v] of Object.entries(job.frame_timings??{}))if(Number.isFinite(v))frameTimings[frameOffset+Number(k)]=v*1000
    if(job.status==='completed')return job
    await receipt(INNER_STAGES[job.status],{detail:job.detail,partial:{...job.progress?.partial,frameFraction:partialMax},metrics:{gpu:job.render_device},
      package:job.package_format?{format:job.package_format,bytes:job.package_bytes,stats:job.package_stats}:undefined})
  }
  return job
}
/** The nested job finished: every remaining frame must now be in frames/. */
async function finishDedicated(id){
  const job=await pollInner(id)
  if(job.status!=='completed')throw new Error(job.error||'Native rendering did not complete')
  await mirrorInner(id,job.completed_frames??0)
  for(let i=0;i<spec.frame_count;i++)if(!await exists(`${directory}/frames/${pad(i)}.png`))throw new Error(`Native frame ${i+1} is missing`)
  complete=spec.frame_count
}
async function resumeDedicated(id){
  const record=JSON.parse(await readFile(`${innerRoot()}/${id}/outer-offset.json`,'utf8'))
  frameOffset=retainedFrameOffset(record,await readInner(id),spec)
  await receipt('starting',{detail:'Resuming the prepared native graphics package'})
  await innerApi('')
  await innerApi(`/${id}/finish-local`,{method:'POST'})
  while(true){
    const job=await pollInner(id)
    if(job.status==='completed')break
    await new Promise(r=>setTimeout(r,1000))
  }
  await finishDedicated(id)
}
async function renderDedicated(page){
  let innerId=null,running=true
  await page.exposeFunction('cloudInner',async id=>{innerId=id
    // A retained package resumes with the frame offset it was prepared for.
    await writeFile(`${innerRoot()}/${id}/outer-offset.json`,JSON.stringify({frameOffset}))})
  await receipt('preparing',{detail:'Preparing graphics for native rendering'})
  // Mirrors native progress once the package is submitted; the page surfaces errors.
  const follower=(async()=>{while(running){if(innerId)await pollInner(innerId).catch(()=>{});await new Promise(r=>setTimeout(r,1000))}})()
  try{
    await page.evaluate(async({spec,offset,streaming})=>{
      const mode=window.__photoMode,player=window.__nadocTest.animPlayer,scene=window.__nadocScene
      const gl=document.getElementById('canvas').getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info')
      const gpu=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
      if(/swiftshader|llvmpipe|software|unknown/i.test(gpu))throw new Error('Hardware browser GPU required')
      const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
      const {renderDedicatedVideo,dedicatedEligibility}=await import('/src/ui/dedicated_local_video.js')
      const {trackWorkerStages}=await import('/src/ui/video_worker_progress.js')
      const overlay=createEMFieldOverlay(scene)
      try{
        if(spec.em){await window.cloudPhase('em_analysis','Calculating optical field',null,{key:'em',done:0,total:1});const response=await fetch('/api/em-analysis/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(spec.em)});if(!response.ok)throw new Error(await response.text());overlay.show(await response.json(),spec.overlay);mode.resync();await window.cloudPhase('preparing','Optical field ready',null,{key:'em',done:1,total:1})}
        mode.setPathTraceExportBackend('optix');mode.setPathTracing(true)
        window.__nadocTest.pauseViewerRenderingForTest()
        // Stage bars: trajectory, EM analysis and per-frame preparation.
        const stages=trackWorkerStages({animation:spec.animation,player,format:spec.format,
          report:(status,detail,partial,stage)=>void window.cloudPhase(status,detail,partial,stage).catch(()=>{})})
        const args={animation:spec.animation,player,photoRenderer:mode,width:spec.width,height:spec.height,
          localContext:{document:{...spec.document,name:spec.document.name??spec.document.metadata?.name},scene},
          options:{format:spec.format,fps:spec.fps},
          onPhase:(key,info)=>{
            if(key==='session'&&info)stages.frame(info)
            else if(['capture','encode','save'].includes(key))stages.finishPreparation()
          }}
        const reason=dedicatedEligibility(args)
        if(reason){stages.stop();throw new Error(`The dedicated renderer cannot render this animation: ${reason}`)}
        try{await renderDedicatedVideo(args,{range:{start:spec.start_frame+offset,count:spec.frame_count-offset},keepFrames:true,streaming,onJob:job=>window.cloudInner(job.id)})}
        finally{stages.stop()}
      }finally{overlay.dispose();mode.deactivate()}
    },{spec,offset:frameOffset,streaming})
  }finally{running=false;await follower}
  await finishDedicated(innerId)
}
let resumedNative=false
const env={...process.env,...(profiling?{NADOC_OPTIX_PROFILE_DIR:directory}:{}),NADOC_WORKSPACE:`${directory}/workspace`,NADOC_DISABLE_SESSION_CACHE:'1',NADOC_RUNPOD_AUTOCONNECT:'0',NADOC_SHARE_AUTOSTART:'0',VITE_API_PORT:apiPort}
try{
  await requireFreePorts([apiPort,uiPort])
  await mkdir(`${directory}/frames`,{recursive:true});await mkdir(env.NADOC_WORKSPACE,{recursive:true})
  await writeFile(`${directory}/document.json`,JSON.stringify(spec.document))
  // Backend local jobs: booting the private app is part of preparation (the
  // card's 'starting' slot belongs to the native renderer after the package).
  await receipt(local&&spec.renderer==='dedicated'?'preparing':'starting',{detail:'Starting the background renderer'})
  start('.venv/bin/python',['-m','uvicorn','backend.api.main:app','--host','127.0.0.1','--port',apiPort],{env})
  const configPath=`${directory}/video-vite.config.mjs`
  await writeFile(configPath,`import base from ${JSON.stringify(pathToFileURL(resolve('frontend/vite.config.js')).href)};export default {...base,cacheDir:${JSON.stringify(directory+'/vite-cache')}}`)
  start(process.execPath,['node_modules/vite/bin/vite.js','--config',configPath,'--host','127.0.0.1','--port',uiPort,'--strictPort'],{cwd:resolve('frontend'),env})
  for(const url of [`http://127.0.0.1:${apiPort}/docs`,`http://127.0.0.1:${uiPort}`]){
    let ready=false
    for(let i=0;i<120;i++){requireRunning(children);try{ready=(await fetch(url,{signal:AbortSignal.timeout(2000)})).ok}catch{}requireRunning(children);if(ready)break;await new Promise(r=>setTimeout(r,500))}
    if(!ready)throw new Error('Application startup timed out')
  }
  if(spec.renderer==='dedicated'){
    // Contiguous saved prefix (cloud checkpoints or an earlier local attempt).
    while(frameOffset<spec.frame_count&&await exists(`${directory}/frames/${pad(frameOffset)}.png`))frameOffset++
    complete=frameOffset
    const retained=await retainedInner()
    if(retained){await resumeDedicated(retained);resumedNative=true}
  }
  if(spec.renderer==='dedicated'&&frameOffset>=spec.frame_count)resumedNative=true   // every frame already saved
  if(!resumedNative){
  browser=await chromium.launch({headless:true,args:local?['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=vulkan','--enable-features=Vulkan','--disable-vulkan-surface']})
  const page=await browser.newPage(profiling&&process.env.NADOC_VIDEO_PROFILE_IDENTITY==='1'?{extraHTTPHeaders:{'Accept-Encoding':'identity'}}:{})
  await page.addInitScript(({appearance,emSettings,emColors})=>{
    localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false}))
    // The exporting browser's EM analysis/display options and colormap.
    if(emSettings)localStorage.setItem('nadoc.em.settings.v1',JSON.stringify(emSettings))
    if(emColors)localStorage.setItem('nadoc.em.colors.v1',JSON.stringify(emColors))
    localStorage.setItem('nadoc.photoProfiles.v1',JSON.stringify({Cloud:{...appearance,pathTracing:false,pathTracePreviewBackend:'webgl'}}))
    localStorage.setItem('nadoc.photoActiveProfile.v1','Cloud')
  },{appearance:spec.appearance,emSettings:spec.em_settings??null,emColors:spec.em_colors??null})
  await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only video input'}}))
  await page.route('**/api/library/open-part',async r=>{
    const response=await page.request.post(`http://127.0.0.1:${apiPort}/api/design/load`,{headers:r.request().headers(),data:{path:`${directory}/document.json`}})
    await r.fulfill({response})
  })
  const cached=[]
  for(let i=0;i<spec.frame_count;i++)if(await exists(`${directory}/frames/${String(i).padStart(6,'0')}.png`))cached.push(i)
  complete=cached.length
  await page.exposeFunction('cloudFrame',async(index,base64,metrics)=>{
    if(!Number.isInteger(index)||index<0||index>=spec.frame_count)throw new Error('Invalid frame index')
    const name=`${directory}/frames/${String(index).padStart(6,'0')}.png`
    const writeStarted=performance.now()
    await writeFile(name+'.tmp',Buffer.from(base64,'base64'));await rename(name+'.tmp',name)
    if(profiling)await appendFile(`${directory}/frame-profile.jsonl`,JSON.stringify({index,received_at:Date.now()/1000,write_ms:performance.now()-writeStarted,...metrics})+'\n')
    complete++;frameTimings[index]=metrics.frame_ms;await receipt('rendering',{last_frame:index,metrics})
  })
  // Once the nested native job holds the package, its receipts own progress;
  // late page 'preparing' heartbeats must not move the card backwards.
  await page.exposeFunction('cloudPhase',(status,detail,partial,stage)=>{
    if(nativeOwnsProgress&&status==='preparing')return
    noteStage(stage);return receipt(status,{detail,partial})
  })
  await page.exposeFunction('cloudBudget',async()=>{if(local)return false;const control=JSON.parse(await readFile(`${directory}/control.json`,'utf8').catch(()=> '{}'));const times=Object.values(frameTimings);const average=times.length?times.reduce((a,b)=>a+b,0)/times.length:0;return control.stop_at && Date.now()+average>=control.stop_at*1000})
  await page.goto(`http://127.0.0.1:${uiPort}/?doc=__cloud_video__&open=cloud.json`)
  await page.waitForFunction(()=>window.__photoMode&&window.__nadocTest?.animPlayer,null,{timeout:60000})
  await page.evaluate(async spec=>{
    const {store}=await import('/src/state/store.js')
    const {desktopLoadRecords}=await import('/src/perf/desktop_loading.js')
    const {settleGeometryLoads}=await import('/src/scene/geometry_loads.js')
    const {prepareVideoView,videoRepresentationSelected}=await import('/src/ui/video_worker_view.js')
    await prepareVideoView(spec,{
      getLoad:()=>desktopLoadRecords().current,getDesign:()=>store.getState().currentDesign,
      setRepresentation:repr=>window.__nadocTest.setRepresentation(repr),
      settleGeometry:()=>settleGeometryLoads({timeout:180000}),
      setColoring:coloringMode=>store.setState({coloringMode}),selected:videoRepresentationSelected,
    })
  },spec)
  await page.locator('#photo-lighting-enabled').evaluate(el=>{el.checked=true;el.dispatchEvent(new Event('change'))})
  await page.waitForFunction(()=>window.__photoMode.isActive())
  if(spec.initial_camera)await page.evaluate(view=>{
    const {camera,controls}=window.__nadocTest
    camera.position.fromArray(view.position);camera.up.fromArray(view.up);camera.fov=view.fov
    camera.updateProjectionMatrix();controls.target.fromArray(view.target);controls.update()
  },spec.initial_camera)
  const dedicated=spec.renderer==='dedicated'
  if(dedicated){
    await renderDedicated(page)
  }else{
  // Trajectory/EM preparation runs first; 'rendering' begins with the frame loop.
  await receipt('preparing',{detail:'Preparing the animation'})
  await page.evaluate(async({spec,cached,profiling})=>{
    const mode=window.__photoMode,player=window.__nadocTest.animPlayer,scene=window.__nadocScene
    const gl=document.getElementById('canvas').getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info')
    const gpu=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
    if(/swiftshader|llvmpipe|software|unknown/i.test(gpu))throw new Error('Hardware browser GPU required')
    const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
    const {photoVideoFrame}=await import('/src/scene/export_video.js')
    const overlay=createEMFieldOverlay(scene);let session
    try{
      if(spec.em){await window.cloudPhase('em_analysis','Calculating optical field',null,{key:'em',done:0,total:1});const response=await fetch('/api/em-analysis/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(spec.em)});if(!response.ok)throw new Error(await response.text());overlay.show(await response.json(),spec.overlay);mode.resync();await window.cloudPhase('preparing','Optical field ready',null,{key:'em',done:1,total:1})}
      mode.setPathTraceExportBackend('optix');mode.setPathTracing(spec.appearance.pathTracing!==false)
      window.__nadocTest.pauseViewerRenderingForTest()
      const {trackWorkerStages}=await import('/src/ui/video_worker_progress.js')
      const stages=trackWorkerStages({animation:spec.animation,player,format:spec.format,
        report:(status,detail,partial,stage)=>void window.cloudPhase(status,detail,partial,stage).catch(()=>{})})
      try{await player.play(spec.animation)}finally{stages.stop()}
      player.pause();player.setLockFov(true)
      session=mode.beginFrameSession(spec.width,spec.height,{followMotion:true,profile:profiling})
      const canvas=Object.assign(document.createElement('canvas'),{width:spec.width,height:spec.height}),ctx=canvas.getContext('2d')
      let currentFrame=0,lastProgress=0
      const onPhase=(_phase,info)=>{if(performance.now()-lastProgress>1000){lastProgress=performance.now();void window.cloudPhase('rendering',`Rendering frame ${currentFrame+1} of ${spec.frame_count}`,{...info,frameFraction:info.done%1||(info.done>0?1:0)}).catch(()=>{})}}
      const render=photoVideoFrame({player,session,canvas,ctx,w:spec.width,h:spec.height,frames:spec.frame_count,onPhase})
      for(let i=0;i<spec.frame_count;i++){
        if(cached.includes(i))continue
        if(await window.cloudBudget()){await window.cloudPhase('budget_exceeded','Budget reserve reached; completed frames are recoverable');return}
        currentFrame=i;await window.cloudPhase('rendering',`Rendering frame ${i+1} of ${spec.frame_count}`)
        const started=performance.now(),startedAt=Date.now()/1000;await render((spec.start_frame+i)/spec.fps)
        const rendered=performance.now(),png=canvas.toDataURL('image/png').split(',')[1],encoded=performance.now()
        await window.cloudFrame(i,png,{frame_ms:encoded-started,diagnostics:session.getDiagnostics?.()??{},gpu,...(profiling?{started_at:startedAt,capture_ms:rendered-started,png_ms:encoded-rendered}: {})})
      }
    }finally{await session?.dispose();player.setLockFov(false);player.stop();overlay.dispose();mode.deactivate()}
  },{spec,cached,profiling})
  }
  }
  await browser?.close();browser=null
  if(complete<spec.frame_count){await receipt('budget_exceeded');}else{
  await receipt('encoding')
  const duration=Math.min(spec.frame_count/spec.fps,spec.animation.keyframes.reduce((n,k)=>n+(k.hold_duration_s??0)+(k.transition_duration_s??0),0)-spec.start_frame/spec.fps)
  const codec=spec.format==='mp4'?['-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart']:['-c:v','libvpx-vp9','-crf','18','-b:v','0','-pix_fmt','yuv420p']
  await wait(start(process.env.NADOC_VIDEO_FFMPEG||'ffmpeg',['-nostdin','-y','-framerate',String(spec.fps),'-i',`${directory}/frames/%06d.png`,'-f','lavfi','-i',`color=c=black:s=${spec.width}x${spec.height}:r=${spec.fps}`,'-filter_complex_threads','1','-filter_complex','[1:v][0:v]overlay=shortest=1:format=auto,format=yuv420p','-t',String(duration),...codec,'-threads','4',`${directory}/video.${spec.format}`]))
  await receipt('verifying',{detail:'Checking encoded frames and checksum'})
  const probe=JSON.parse((await promisify(execFile)(process.env.NADOC_VIDEO_FFPROBE||'ffprobe',['-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=width,height,nb_read_frames:format=duration','-of','json',`${directory}/video.${spec.format}`])).stdout)
  const track=probe.streams?.[0]
  if(track?.width!==spec.width||track?.height!==spec.height||Number(track?.nb_read_frames)!==spec.frame_count||Math.abs(Number(probe.format?.duration)-duration)>1/spec.fps+.002)throw new Error('Encoded video failed frame/dimension/duration verification')
  const hash=createHash('sha256')
  for await(const chunk of createReadStream(`${directory}/video.${spec.format}`))hash.update(chunk)
  await receipt('completed',{duration_s:duration,video_sha256:hash.digest('hex'),probe})
  }
}catch(error){await receipt('failed',{error:error.message});process.exitCode=1}
finally{await receiptQueue;await browser?.close();for(const p of children)if(p.exitCode===null)p.kill('SIGTERM')}
