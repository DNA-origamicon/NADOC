import {activeExportSession} from '../scene/export_progress.js'
import {registerTrajectoryEM} from '../scene/trajectory_em_registry.js'
import {registerEMExport,registerEMClear} from '../scene/em_export.js'
import {createEMFieldOverlay,prepareEMField} from '../scene/em_field.js'
import {collectTrajectoryEMFrames,trajectoryEMFrames} from './em_simulation.js'
import {createEMFrameCache} from './em_frame_cache.js'
import {createEMPlaybackPreparation} from './em_playback_preparation.js'
import {sanitizeEMSettings,loadEMSettings,opticalSettings,displaySettings} from './em_settings.js'

/** Keyframe-owned field preparation. Never writes molecular coordinates or documents. */
export function initEMKeyframes({scene,api,displays,captureSimulation,overlayFactory=createEMFieldOverlay,onStart=()=>{},pollMs=500}) {
 let current=null,overlay=null,generation=0,pendingCleanup=Promise.resolve(),shown=null
 const draw=()=>{if(!shown||!overlay||current!==shown.entry)return;const options=displaySettings(shown.entry.settings)
  if(shown.b)overlay.showTransition(shown.a,shown.b,shown.t,options);else overlay.show(shown.a,options)}
 const recolor=()=>draw()
 window.addEventListener('nadoc:em-colors',recolor)
 const supports=ctrl=>!!ctrl&&Object.values(displays).some(get=>get()===ctrl)
 async function request(method,path,body,signal){
  let detail
  const result=await api._request(method,path,body,{signal,suppressBusy:true,protectedRetry:false,timeoutMs:190000,
   onError:(_,error)=>{detail=typeof error==='string'?error:error?.message}})
  if(!result)throw new Error(detail||'Trajectory EM preparation failed. Check EM analysis settings and try again.')
  return result
 }
 function report(options,text,progress){
  const session=activeExportSession(), state=session?.snapshot();if(state&&!state.finished)session.tick(state.key,state.done,state.total,text)
  for(const node of document.querySelectorAll('[data-trajectory-em-status]'))if(node.dataset.trajectoryEmStatus===options.keyframeId){node.textContent=text;node._setPreviewProgress?.(progress)}
  // Structured solver progress for exporters (e.g. the background video worker's stage bars).
  if(progress?.total>0)window.dispatchEvent(new CustomEvent('nadoc:trajectory-em-progress',{detail:{keyframeId:options.keyframeId,done:progress.done,total:progress.total,complete:!!progress.complete}}))
 }
 function suspend(ctrl){
  if(ctrl&&current?.ctrl!==ctrl)return
  generation++;const old=current;current=null;shown=null;overlay?.clear()
  old?.abort.abort();old?.cache?.dispose()
  old?.releasePlayback?.()
  if(old?.id)pendingCleanup=pendingCleanup.then(()=>request('DELETE',`/em-analysis/trajectories/${old.id}`).catch(()=>{}))
 }
 async function watch(entry){
  const live=()=>current===entry&&!entry.abort.signal.aborted
  while(live()){
   const progress=await request('GET',`/em-analysis/trajectories/${entry.id}`,undefined,entry.abort.signal)
   if(!live())return
   entry.ready=progress.frames
   entry.complete=progress.status==='complete'
   entry.error=['failed','cancelled'].includes(progress.status)?progress.error||'Trajectory EM calculation stopped.':null
   report(entry.options,`EM analysis: ${progress.completed}/${progress.total} trajectory frames calculated`,{active:!entry.complete&&!entry.error,complete:entry.complete,done:progress.completed,total:progress.total})
   if(entry.error||entry.complete)return
   await new Promise(resolve=>setTimeout(resolve,pollMs))
  }
 }
 async function prepare(entry,data,particles){
  await pendingCleanup
  const live=()=>current===entry&&!entry.abort.signal.aborted
  // A keyframe may play backwards.  The solver receives the complete, ascending
  // source interval; the animation player still chooses its display direction.
  const requestedStart=entry.options.start??0,requestedEnd=entry.options.end??data.frames.length-1
  const start=Math.max(0,Math.min(requestedStart,requestedEnd))
  const end=Math.min(data.frames.length-1,Math.max(requestedStart,requestedEnd))
  if(start>end)throw new Error('The selected trajectory EM range is unavailable.')
  report(entry.options,'Preparing trajectory EM inputs…',{active:true,complete:false,done:0,total:0})
  const frames=await collectTrajectoryEMFrames({...data,frames:data.frames.slice(start,end+1),
   frameStart:(data.frameStart??0)+start*(data.frameStep??1),
   readFrame:data.readFrame?i=>data.readFrame(start+i):undefined},particles,entry.stationary,live)
  if(!live())return false
  const job=await request('POST','/em-analysis/trajectories',{frames:frames.map(f=>({frame_index:f.frame_index,input:{particles:f.particles,...opticalSettings(entry.settings)}}))})
  if(!live()){await request('DELETE',`/em-analysis/trajectories/${job.id}`).catch(()=>{});return false}
  entry.id=job.id;entry.frames=new Map(frames.map(f=>[f.frame_index,f]));entry.ready=[];entry.complete=false;entry.error=null
  entry.cache=createEMFrameCache({load:(index,ordinal,signal)=>request('GET',`/em-analysis/trajectories/${job.id}/frames/${ordinal}`,undefined,signal),
   prepare:field=>{if(field.intensity)prepareEMField(field,displaySettings(entry.settings))}})
  entry.releasePlayback=()=>entry.ctrl.setEMPlaybackPreparation?.(null)
  entry.ctrl.setEMPlaybackPreparation?.(createEMPlaybackPreparation({batch:{byIndex:entry.frames,get ready(){return entry.ready},get complete(){return entry.complete},cache:entry.cache},live,
   onError:error=>report(entry.options,error.message)}))
  entry.watching=watch(entry).catch(error=>{if(live()){entry.error=error.message;report(entry.options,error.message)}})
  return true
 }
 async function begin(ctrl,options){
  if(!options){suspend(ctrl);return true}
  if(!supports(ctrl))throw new Error('Trajectory EM is unavailable for this display.')
  const data=ctrl.emTrajectory?.()
  if(!data?.frames)throw new Error('Load the selected trajectory before preparing EM.')
  const settings=sanitizeEMSettings(options.settings??loadEMSettings())
  const particles=captureSimulation()
  const key=JSON.stringify([data.key,ctrl.activeJobId?.(),options.start,options.end,settings,particles.map(p=>[p.id,p.diameter_nm])])
  if(current?.key!==key||current.ctrl!==ctrl){
   suspend();onStart()
   const entry={key,ctrl,options,settings,abort:new AbortController(),stationary:displays.md?.()===ctrl}
   current=entry;entry.preparing=prepare(entry,data,particles)
  }else current.options=options
  const entry=current
  if(!await entry.preparing||current!==entry)return false
  return {entry,data}
 }
 async function prepareAll(ctrl,options){
  if(!options){suspend(ctrl);return true}
  const started=await begin(ctrl,options)
  if(!started)return false
  const {entry}=started
  while(!entry.complete){
   if(entry.error)throw new Error(entry.error)
   await new Promise(resolve=>setTimeout(resolve,pollMs))
   if(current!==entry)return false
  }
  if(entry.error)throw new Error(entry.error)
  // The solver's completion list only says fields exist on the backend.  Buffer
  // the first interpolation pair before reporting this keyframe ready, otherwise
  // the animation appears to freeze after its first molecular frame while those
  // two display volumes download and are prepared.
  const initial=[...entry.frames.keys()].slice(0,2)
  entry.cache.protect(initial)
  if(initial.length&&!await entry.cache.ensure(entry.ready,initial))return false
  void entry.cache.prefetch(entry.ready,initial[0]).catch(error=>report(options,error.message))
  return current===entry
 }
 async function settle(ctrl,options){
  if(!options){suspend(ctrl);return true}
  const started=await begin(ctrl,options)
  if(!started)return false
  const {entry,data}=started,token=generation
  try{
   const blend=data.transition&&data.transition.t>0&&data.transition.t<1?data.transition:null
   const indices=blend?[blend.from,blend.to]:[data.currentIndex]
   if(!indices.every(i=>entry.frames.has(i)))throw new Error('This trajectory frame is outside the selected EM analysis range.')
   while(!indices.every(i=>entry.ready.includes(i))){
    if(entry.error)throw new Error(entry.error)
    if(entry.complete)throw new Error('Trajectory EM completed without the requested frame.')
    await new Promise(resolve=>setTimeout(resolve,pollMs))
    if(current!==entry)return false
   }
   entry.cache.protect(indices)
   if(!await entry.cache.ensure(entry.ready,indices)||current!==entry)return false
   const latest=ctrl.emTrajectory?.()
   if(latest?.key!==data.key||latest.currentIndex!==data.currentIndex||JSON.stringify(latest.transition&&[latest.transition.from,latest.transition.to,latest.transition.t])!==JSON.stringify(data.transition&&[data.transition.from,data.transition.to,data.transition.t]))return false
   const expected=blend?trajectoryEMFrames({...data,frames:[blend.frame]},entry.frames.get(blend.from).particles,entry.stationary)[0].particles:entry.frames.get(data.currentIndex).particles
   const actual=captureSimulation()
   if(actual.length!==expected.length||actual.some((p,i)=>p.id!==expected[i].id||p.diameter_nm!==expected[i].diameter_nm||p.center_nm.some((v,j)=>Math.abs(v-expected[i].center_nm[j])>1e-5)))throw new Error('Trajectory EM does not match the displayed nanoparticle positions.')
   overlay??=overlayFactory(scene)
   // Remember what is shown so a legend colormap change can recolor it in place.
   shown=blend?{entry,a:entry.cache.get(blend.from),b:entry.cache.get(blend.to),t:blend.t}:{entry,a:entry.cache.get(data.currentIndex)}
   draw()
   // Keep the next solved fields warm for uninterrupted preview playback while
   // retaining the strict byte budget enforced by EMFrameCache.
   void entry.cache.prefetch(entry.ready,data.currentIndex).catch(error=>report(options,error.message))
   report(options,blend?'EM visual interpolation between calculated frames.':'EM field ready for this trajectory frame.',{active:false,complete:entry.complete,done:entry.ready.length,total:entry.frames.size})
   return true
  }catch(error){
   if(token!==generation)return false
   overlay?.clear();report(options,error.message);throw error
  }
 }
 const unregister=registerTrajectoryEM({supports,prepare:prepareAll,settle,suspend})
 const clear=registerEMClear(scene,()=>suspend())
 const exportHook=registerEMExport(scene,async()=>{if(current&&await settle(current.ctrl,current.options)===false)throw new Error('Trajectory EM changed during export. Wait for preparation before exporting.')})
 return {prepare:prepareAll,settle,suspend,dispose(){suspend();unregister();clear();exportHook();window.removeEventListener('nadoc:em-colors',recolor);overlay?.dispose()}}
}
