/** Bounded video chunks go to disk; history and calibration survive browser reload. */
export function localVideoDevice() {
  const gl=document.getElementById('canvas')?.getContext('webgl2')
  const ext=gl?.getExtension('WEBGL_debug_renderer_info')
  return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
}

export async function withVideoHistory(args,render,{getSpec,fetchImpl=fetch,onChanged=()=>{},onJob=()=>{}}) {
  const controller=new AbortController(),abort=()=>controller.abort(args.signal?.reason)
  args.signal?.addEventListener('abort',abort,{once:true})
  if(args.signal?.aborted)abort()
  const signal=controller.signal,request=async(path,body,method='POST',useSignal=true)=>{
    const response=await fetchImpl(`/api/video-jobs${path}`,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body),...(useSignal?{signal}:{})})
    const value=await response.json();if(!response.ok)throw new Error(value.detail||'Could not save video')
    return value
  }
  let job,timer,finished=false,done=0,detail='Preparing local render',status='rendering',progressChain=Promise.resolve()
  const timings={}
  let measuredDevice=null
  try {
    signal.throwIfAborted()
    let spec=null
    try{spec=await getSpec()}catch{/* Unsupported cloud inputs can still render locally. */}
    signal.throwIfAborted()
    const settings=args.photoRenderer.getSettings?.()??{},fps=args.options?.fps??args.animation.fps??30
    const frames=Math.ceil(args.animation.keyframes.reduce((n,k)=>n+(k.hold_duration_s??0)+(k.transition_duration_s??0),0)*fps)
    const format=args.options?.format??'webm',backend=settings.pathTracing===false?'raster':settings.pathTraceExportBackend??'webgpu'
    job=await request('/local',{name:args.animation.name??'Animation',design_name:spec?.document?.name??'NADOC',format,width:args.width,height:args.height,fps,frames,
      render_backend:backend,render_device:localVideoDevice(),em_wavelength:spec?.em?.wavelength_nm??null,samples:settings.pathTraceSamples??16,
      calibration_spec:spec?{...spec,width:args.width,height:args.height,fps,frame_count:frames,start_frame:0,format}:null})
    onJob(job)
    const progress=()=>{progressChain=progressChain.then(async()=>{
      if(finished||signal.aborted)return
      const row=await request(`/${job.id}/local-progress`,{completed_frames:done,detail,status,measured_frame_seconds:Object.keys(timings).length?Object.values(timings).reduce((a,b)=>a+b,0)/Object.keys(timings).length:null})
      if(row.status==='cancelled')controller.abort()
    }).catch(error=>{if(!signal.aborted)controller.abort(error)})}
    timer=setInterval(progress,3000);onChanged()
    const put=async(data,position)=>{
      // GIF uses the same bounded upload path after its existing in-memory encoder.
      const blob=data instanceof Blob?data:new Blob([data])
      for(let offset=0;offset<blob.size;offset+=1024*1024){
        signal.throwIfAborted()
        const response=await fetchImpl(`/api/video-jobs/${job.id}/chunk?offset=${position+offset}`,{method:'PUT',body:blob.slice(offset,offset+1024*1024),signal})
        if(!response.ok)throw new Error((await response.json()).detail||'Video write failed')
      }
    }
    let position=0
    const writable=new WritableStream({write:async chunk=>{
      const data=chunk.data??chunk,at=chunk.position??position
      await put(data,at);position=at+(data.byteLength??data.size)
    }})
    await render({...args,signal,videoDestination:format==='gif'?undefined:writable,
      onArtifact:blob=>put(blob,0),
      onFrameTiming:(index,ms,diagnostics)=>{timings[index]=ms/1000;if(diagnostics?.device)measuredDevice=diagnostics.device;args.onFrameTiming?.(index,ms,diagnostics)},
      onPhase:(phase,info)=>{args.onPhase?.(phase,info);detail=info?.detail??phase;status=phase==='encode'||phase==='save'?'encoding':'rendering';if(info?.done!=null)done=Math.floor(info.done)},
    })
    signal.throwIfAborted();clearInterval(timer);await progressChain
    finished=true
    await request(`/${job.id}/local-complete`,{frame_timings:timings,render_device:measuredDevice})
    onChanged()
  }catch(error){
    finished=true
    if(job)await request(`/${job.id}/local-progress`,{status:signal.aborted?'cancelled':'failed',completed_frames:done,error:String(error.message).slice(0,2000)},'POST',false).catch(()=>{})
    onChanged()
    if(signal.aborted)throw new DOMException('Cancelled','AbortError')
    throw error
  }finally{
    clearInterval(timer);args.signal?.removeEventListener('abort',abort)
  }
}
