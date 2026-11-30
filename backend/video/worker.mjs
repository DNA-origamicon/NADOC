/** Bounded one-frame capture, durable PNG checkpoints, disk-based video encoding. */
import {readFile,writeFile,mkdir,rename,access,appendFile} from 'node:fs/promises'
import {spawn} from 'node:child_process'
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {createReadStream} from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {chromium} from '../../frontend/node_modules/playwright/index.mjs'
const directory=resolve(process.argv[2]),spec=JSON.parse(await readFile(`${directory}/input.json`,'utf8'))
const children=[];let browser,complete=0
const local=process.env.NADOC_VIDEO_LOCAL==='1', apiPort=process.env.NADOC_VIDEO_API_PORT||'8002', uiPort=process.env.NADOC_VIDEO_UI_PORT||'5175'
const profiling=process.env.NADOC_VIDEO_PROFILE==='1'
const frameTimings={}
let receiptQueue=Promise.resolve()
const atomic=async(name,data)=>{await writeFile(`${directory}/${name}.tmp`,JSON.stringify(data));await rename(`${directory}/${name}.tmp`,`${directory}/${name}`)}
const receipt=(status,extra={})=>{const data={status,completed_frames:complete,frames:spec.frame_count,frame_timings:{...frameTimings},updated_at:Date.now()/1000,...extra};receiptQueue=receiptQueue.then(()=>atomic('progress.json',data));return receiptQueue}
const start=(cmd,args,options={})=>{const p=spawn(cmd,args,{stdio:'inherit',...options});children.push(p);return p}
const wait=p=>new Promise((resolve,reject)=>{p.on('error',reject);p.on('exit',code=>code===0?resolve():reject(new Error(`Process failed (${code})`)))})
const exists=async path=>{try{await access(path);return true}catch{return false}}
const env={...process.env,...(profiling?{NADOC_OPTIX_PROFILE_DIR:directory}:{}),NADOC_WORKSPACE:`${directory}/workspace`,NADOC_DISABLE_SESSION_CACHE:'1',NADOC_RUNPOD_AUTOCONNECT:'0',NADOC_SHARE_AUTOSTART:'0',VITE_API_PORT:apiPort}
try{
  await mkdir(`${directory}/frames`,{recursive:true});await mkdir(env.NADOC_WORKSPACE,{recursive:true})
  await writeFile(`${directory}/document.json`,JSON.stringify(spec.document))
  await receipt('starting')
  start('.venv/bin/python',['-m','uvicorn','backend.api.main:app','--host','127.0.0.1','--port',apiPort],{env})
  const configPath=`${directory}/video-vite.config.mjs`
  await writeFile(configPath,`import base from ${JSON.stringify(pathToFileURL(resolve('frontend/vite.config.js')).href)};export default {...base,cacheDir:${JSON.stringify(directory+'/vite-cache')}}`)
  start(process.execPath,['node_modules/vite/bin/vite.js','--config',configPath,'--host','127.0.0.1','--port',uiPort,'--strictPort'],{cwd:resolve('frontend'),env})
  for(const url of [`http://127.0.0.1:${apiPort}/docs`,`http://127.0.0.1:${uiPort}`]){
    let ready=false
    for(let i=0;i<120;i++){try{ready=(await fetch(url)).ok}catch{}if(ready)break;await new Promise(r=>setTimeout(r,500))}
    if(!ready)throw new Error('Application startup timed out')
  }
  browser=await chromium.launch({headless:true,args:local?['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=vulkan','--enable-features=Vulkan','--disable-vulkan-surface']})
  const page=await browser.newPage(profiling&&process.env.NADOC_VIDEO_PROFILE_IDENTITY==='1'?{extraHTTPHeaders:{'Accept-Encoding':'identity'}}:{})
  await page.addInitScript(appearance=>{
    localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false}))
    localStorage.setItem('nadoc.photoProfiles.v1',JSON.stringify({Cloud:{...appearance,pathTracing:false,pathTracePreviewBackend:'webgl'}}))
    localStorage.setItem('nadoc.photoActiveProfile.v1','Cloud')
  },spec.appearance)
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
  await page.exposeFunction('cloudPhase',(status,detail,partial)=>receipt(status,{detail,partial}))
  await page.exposeFunction('cloudBudget',async()=>{if(local)return false;const control=JSON.parse(await readFile(`${directory}/control.json`,'utf8').catch(()=> '{}'));const times=Object.values(frameTimings);const average=times.length?times.reduce((a,b)=>a+b,0)/times.length:0;return control.stop_at && Date.now()+average>=control.stop_at*1000})
  await page.goto(`http://127.0.0.1:${uiPort}/?doc=__cloud_video__&open=cloud.json`)
  await page.waitForFunction(()=>window.__photoMode&&window.__nadocTest?.animPlayer,null,{timeout:60000})
  await page.evaluate(async spec=>{
    const {store}=await import('/src/state/store.js')
    store.setState({coloringMode:spec.coloring_mode??'strand'})
    await window.__nadocTest.setRepresentation(spec.representation??'full')
  },spec)
  await page.locator('#photo-lighting-enabled').evaluate(el=>{el.checked=true;el.dispatchEvent(new Event('change'))})
  await page.waitForFunction(()=>window.__photoMode.isActive())
  if(spec.initial_camera)await page.evaluate(view=>{
    const {camera,controls}=window.__nadocTest
    camera.position.fromArray(view.position);camera.up.fromArray(view.up);camera.fov=view.fov
    camera.updateProjectionMatrix();controls.target.fromArray(view.target);controls.update()
  },spec.initial_camera)
  await receipt('rendering')
  await page.evaluate(async({spec,cached,profiling})=>{
    const mode=window.__photoMode,player=window.__nadocTest.animPlayer,scene=window.__nadocScene
    const gl=document.getElementById('canvas').getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info')
    const gpu=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
    if(/swiftshader|llvmpipe|software|unknown/i.test(gpu))throw new Error('Hardware browser GPU required')
    const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
    const {photoVideoFrame}=await import('/src/scene/export_video.js')
    const overlay=createEMFieldOverlay(scene);let session
    try{
      if(spec.em){await window.cloudPhase('em_analysis','Calculating optical field');const response=await fetch('/api/em-analysis/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(spec.em)});if(!response.ok)throw new Error(await response.text());overlay.show(await response.json(),spec.overlay);mode.resync()}
      mode.setPathTraceExportBackend('optix');mode.setPathTracing(spec.appearance.pathTracing!==false)
      window.__nadocTest.pauseViewerRenderingForTest()
      await player.play(spec.animation);player.pause();player.setLockFov(true)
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
  await browser.close();browser=null
  if(complete<spec.frame_count){await receipt('budget_exceeded');}else{
  await receipt('encoding')
  const duration=Math.min(spec.frame_count/spec.fps,spec.animation.keyframes.reduce((n,k)=>n+(k.hold_duration_s??0)+(k.transition_duration_s??0),0)-spec.start_frame/spec.fps)
  const codec=spec.format==='mp4'?['-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart']:['-c:v','libvpx-vp9','-crf','24','-b:v','0','-pix_fmt','yuv420p']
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
