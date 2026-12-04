/** Sidebar native video capture. Only derived graphics cross the API boundary. */
import {createDedicatedCapture} from '../scene/photo_renderer/dedicated_capture.js'
import {createEncoderPool,createPackageAssets,encodeAsset,externalizeBuffers,PACKAGE_FORMAT_V2} from '../scene/photo_renderer/dedicated_package_codec.js'
import {withMediaExport} from '../shared/media_export_activity.js'
import {assertPlacementExportSafe} from '../viewer/placement_scene_guard.js'

// Server accepts up to 16 MiB per chunk; fewer round trips per buffer.
const UPLOAD_CHUNK=8*1024*1024

export function dedicatedEligibility(args) {
  const s=args.photoRenderer.getSettings(),doc=args.localContext?.document
  if(!s.pathTracing||s.pathTraceExportBackend!=='optix')return 'Browser renderer selected'
  if(!['mp4','webm'].includes(args.options?.format))return 'GIF uses the browser exporter'
  if(s.outline||s.depthCue)return 'Figure effects use the browser exporter'
  if((doc?.annotations?.length)||(doc?.zoom_volumes?.length))return 'Annotations and zoom insets use the browser exporter'
  if(args.animation.keyframes.some(k=>k.text?.text||typeof k.text==='string'&&k.text))return 'Animation text uses the browser exporter'
  let points=false
  args.localContext?.scene?.traverseVisible(o=>{if(o.isPoints&&o.userData.emSamples&&o.material?.visible!==false)points=true})
  return points?'EM points use the browser exporter':''
}

export function frameRange(animation,fps,start=0,count=null) {
  const total=Math.ceil(animation.keyframes.reduce((n,k)=>n+(k.hold_duration_s??0)+(k.transition_duration_s??0),0)*fps)
  count=count??total-start
  if(!Number.isInteger(start)||start<0||!Number.isInteger(count)||count<1||start+count>total)throw new Error(`Choose a frame range within 0–${total-1}.`)
  return {start,count}
}

export function initDedicatedRange(anchor) {
  const host=document.createElement('details');host.className='pxr-note'
  host.innerHTML='<summary>Video frame range</summary><label class="pxr-row"><span class="pxr-lbl">First frame (0-based)</span><input data-native-start class="pxr-sel" type="number" min="0" step="1" value="0"></label><label class="pxr-row"><span class="pxr-lbl">Frame count</span><input data-native-count class="pxr-sel" type="number" min="1" step="1" placeholder="All remaining"></label><p>MP4/WebM renders in a background NADOC worker on this machine; this tab can close after the job appears below. Native OptiX scenes use the compiled dedicated renderer; other scenes use the browser renderer inside the worker. GIF renders in this tab.</p>'
  const hint=document.createElement('p');hint.className='pxr-note';hint.dataset.localRenderer=''
  anchor?.before(hint,host)
  return {describe:args=>{const reason=dedicatedEligibility(args);hint.textContent=!['mp4','webm'].includes(args.options?.format)?'GIF renders in this tab':reason?`Background worker · browser renderer (${reason})`:'Background worker · compiled Native OptiX renderer'},read:()=>({start:Number(host.querySelector('[data-native-start]').value),count:host.querySelector('[data-native-count]').value===''?null:Number(host.querySelector('[data-native-count]').value)}),dispose:()=>{host.remove();hint.remove()}}
}

export async function renderDedicatedVideo(args,{fetchImpl=fetch,onChanged=()=>{},onJob=()=>{},range={start:0,count:null},getSpec=async()=>null,keepFrames=false,streaming=false}={}) {
  const signal=args.signal
  const api=async(path,options={},abortable=true)=>{
    const response=await fetchImpl(`/api/video-jobs${path}`,{...options,...(abortable?{signal}:{})})
    const value=await response.json();if(!response.ok)throw new Error(typeof value.detail==='string'?value.detail:JSON.stringify(value.detail??value))
    return value
  }
  const post=(path,value,abortable=true)=>api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)},abortable)
  const s=args.photoRenderer.getSettings(),fps=Math.max(1,Math.min(60,args.options?.fps??args.animation.fps??30))
  const {start,count}=frameRange(args.animation,fps,range.start,range.count)
  let job,session,heartbeat,submitted=false
  const cellAssets=new Map(),frames=[]
  // v2 package: every buffer is a deduplicated, losslessly encoded asset.
  let encoder=null
  const pkg=createPackageAssets(async bytes=>{
    signal?.throwIfAborted()
    const blob=new Blob([bytes]),token=crypto.randomUUID().replaceAll('-','')
    for(let offset=0;offset<Math.max(1,blob.size);offset+=UPLOAD_CHUNK){
      await api(`/dedicated/${job.id}/asset/${token}?offset=${offset}`,{method:'PUT',body:blob.slice(offset,offset+UPLOAD_CHUNK)})
    }
    return post(`/dedicated/${job.id}/asset/${token}`)
  },{encode:(data,options)=>(encoder??=createEncoderPool())?encoder.encode(data,options):encodeAsset(data,options)})
  const asset=(data,options)=>{signal?.throwIfAborted();return pkg.put(data,options)}
  try{
    assertPlacementExportSafe(args.localContext?.scene);signal?.throwIfAborted()
    let spec=null;try{spec=await getSpec()}catch{/* Local capture includes live trajectory state without a cloud dependency package. */}
    job=await post('/dedicated',{name:args.animation.name??'Animation',design_name:args.localContext?.document?.name??'NADOC',
      width:args.width,height:args.height,fps,frames:count,format:args.options.format,
      render_backend:'optix-dedicated',render_device:'Starting local GPU',samples:s.pathTraceSamples??16,
      em_wavelength:spec?.em?.wavelength_nm??null,calibration_spec:spec?{...spec,start_frame:start,frame_count:count}:null,
      ...(keepFrames?{keep_frames:true}:{})},false)
    onJob(job)
    signal?.throwIfAborted()
    heartbeat=setInterval(()=>{void post(`/dedicated/${job.id}/heartbeat`).catch(()=>{})},30000)
    onChanged()
    await withMediaExport(async()=>{
      try{
        args.onPhase?.('prepare')
        await args.player.play(args.animation);signal?.throwIfAborted();args.player.pause()
        args.player.assertExportSampling?.(fps);args.player.setLockFov?.(true)
        let current,requestName,shaderName
        session=args.photoRenderer.beginFrameSession(args.width,args.height,{followMotion:true,signal,
          packageRequest:async request=>{requestName=await asset(JSON.stringify(await externalizeBuffers(request,asset)),{text:true})},
          captureTile:createDedicatedCapture(async post=>{
            // Depth and every EM cell array encode/upload concurrently.
            const depth=asset(post.depth)
            post.cells=await Promise.all(post.cells.map(async cell=>{
              if(cell.arrays){
                const refs=Object.fromEntries(await Promise.all(Object.entries(cell.arrays).map(async([key,data])=>[key,await asset(data)])))
                cellAssets.set(cell.id,refs)
              }
              if(!cellAssets.has(cell.id))throw new Error('Missing prepared EM field')
              return cellAssets.get(cell.id)
            }))
            post.depth=await depth
            shaderName??=await asset(JSON.stringify(post.shaders),{text:true});post.shaders=shaderName
            current.tiles.push({request:requestName,post})
          })})
        for(let ordinal=0;ordinal<count;ordinal++){
          signal?.throwIfAborted()
          if(streaming && ordinal){
            while(true){
              const row=await api(`/${job.id}`)
              if(['failed','cancelled'].includes(row.status))throw new Error(row.error??'Streaming render stopped')
              if(ordinal-(row.completed_frames??0)<4)break
              await new Promise(resolve=>setTimeout(resolve,250));signal?.throwIfAborted()
            }
          }
          current={index:start+ordinal,tiles:[]}
          args.onPhase?.('session',{done:ordinal,total:count,detail:`Preparing frame ${ordinal+1}/${count} for Native OptiX`})
          args.player.seekTo((start+ordinal)/fps)
          if(await args.player.settleFrame?.({exact:true})===false)throw new Error('Animation frame is not ready')
          if(args.player.getActiveTextOverlay?.()?.text)throw new Error('Animation text requires the browser exporter')
          await session.settleOverlays?.();await session.renderFrameToCanvas();frames.push(current)
          if(streaming)await post(`/dedicated/${job.id}/frame/${ordinal}`,{format:PACKAGE_FORMAT_V2,width:args.width,height:args.height,fps,frames:[current],assets:pkg.assets,encodings:pkg.encodings})
        }
      }finally{
        args.player.setLockFov?.(false)
        try{await session?.dispose()}finally{args.player.stop()}
      }
    })
    signal?.throwIfAborted()
    if(streaming)await post(`/dedicated/${job.id}/seal`)
    else await post(`/dedicated/${job.id}/start`,{format:PACKAGE_FORMAT_V2,width:args.width,height:args.height,fps,frames,assets:pkg.assets,encodings:pkg.encodings,package_stats:pkg.stats})
    submitted=true;clearInterval(heartbeat);onChanged()
    while(true){
      signal?.throwIfAborted()
      const row=await api(`/${job.id}`)
      const phase=row.status==='encoding'?'encode':row.status==='verifying'?'save':'capture'
      args.onPhase?.(phase,{done:row.completed_frames+(row.progress?.partial?.frameFraction??0),total:count,detail:row.detail})
      if(row.status==='completed'){onChanged();return row}
      if(row.status==='cancelled')throw new DOMException('Cancelled','AbortError')
      if(row.status==='failed')throw new Error(row.error??'Native rendering failed')
      await new Promise(resolve=>setTimeout(resolve,500))
    }
  }catch(error){
    if(job){
      await post(`/${job.id}/cancel`,undefined,false).catch(()=>{})
      onChanged()
    }
    if(signal?.aborted)throw new DOMException('Cancelled','AbortError')
    throw error
  }finally{clearInterval(heartbeat);encoder?.dispose();if(!submitted)onChanged()}
}
