import {errorDetailToMessage} from '../api/client.js'
import {holdMediaExport} from '../shared/media_export_activity.js'
import {initDedicatedRange} from './dedicated_local_video.js'
import {backendRenderer,submitBackendVideo,usesBackendWorker} from './backend_local_video.js'
import {initVideoHistory,videoJobCard} from './video_history.js'
import {withVideoHistory,localVideoDevice} from './local_video_history.js'
import {formatCost,formatRelaxTime,stockBadge} from './runpod_gpu_options.js'
import {renderPreflightRows} from './runpod_status.js'
import {escapeHTML as esc,submissionGate,jobProgress} from './cloud_video_model.js'
import './cloud_video.css'

/** Submission is the sole paid action. Closing the review never launches work. */
export function initCloudVideo({anchor,getSpec,getLocalArgs,fetchImpl=fetch}) {
  const button=document.createElement('button');button.className=anchor?.className||'pxr-btn';button.textContent='Render on RunPod';button.id='photo-runpod-export-btn';anchor?anchor.after(button):document.body.append(button)
  const dialog=document.createElement('dialog');dialog.className='cloud-video modal modal--xl';dialog.setAttribute('aria-label','Render on RunPod')
  dialog.innerHTML=`<header class="modal__header"><span class="modal__title">Render on RunPod</span></header><div class="modal__body"><p class="cloud-summary"></p>
    <p>Rendering uses the captured Appearance settings on the selected GPU. Completed frames are downloaded as checkpoints. Jobs continue when this dialog closes. After remote supervision is armed, rendering can also continue while this computer is off. The pod saves the finished video to persistent storage and terminates; NADOC retrieves it on reconnect.</p>
    <div class="cloud-inputs"><label>First frame (0-based)<input data-start type="number" min="0" value="0"></label>
    <label>Frame count<input data-count type="number" min="1"></label>
    <label>Format<select data-format><option value="mp4">MP4 (H.264)</option><option value="webm">WebM (VP9)</option></select></label>
    <label>Cumulative cloud spending cap ($)<input data-budget type="number" min="0.01" step="0.25" value="3"></label></div>
    <p>When the cap is approached, the pod stops and downloaded frames remain available. Choose Finish locally to render the missing frames without further cloud spending.</p><button class="btn" data-refresh>Refresh estimate</button><div data-resources></div>
    <p data-message role="status"></p></div><footer class="modal__actions"><button class="btn btn--ghost" data-cancel>Cancel</button><button class="btn btn--primary" data-submit disabled>Submit</button></footer>`
  document.body.append(dialog)
  const jobHost=document.createElement('div');jobHost.className='cloud-video-jobs';jobHost.dataset.jobs='';jobHost.hidden=true
  const sidebar=document.getElementById('tab-content-photo')
  if(sidebar)sidebar.append(jobHost);else if(anchor)anchor.after(jobHost);else document.body.append(jobHost)
  const $=s=>s==='[data-jobs]'?jobHost:dialog.querySelector(s)
  let preview=null,selected=null,spec=null,busy=false,timer=null,generation=0,requestId=null,disposed=false
  async function api(path,options={}) {
    const response=await fetchImpl(`/api/video-jobs${path}`,options)
    const value=await response.json()
    if(!response.ok)throw new Error(errorDetailToMessage(value.detail, `Video request failed (${response.status})`))
    return value
  }
  let releaseNativePreview=null, localJobId=null, liveProgress=null, cancelLocal=null, rowsCache=[], pollVersion=0, pollInFlight=false
  function paintJobs(){
    const visible=rowsCache.filter(j=>!jobProgress(j).terminal)
    jobHost.hidden=!visible.length
    jobHost.innerHTML=visible.map(job=>videoJobCard(job.id===localJobId&&liveProgress?{...job,live_progress:liveProgress}:job)).join('')
  }
  function localJob(job){pollVersion++;localJobId=job.id;rowsCache=[...rowsCache.filter(j=>j.id!==job.id),job];paintJobs()}
  const nativeRange=initDedicatedRange(anchor)
  const history=initVideoHistory({anchor:button,api,refresh:jobs})
  const historyAccess=document.createElement('div');historyAccess.className='pxr-col'
  const settings=anchor?.closest('fieldset')
  if(settings){historyAccess.append(history.button);settings.after(historyAccess)}
  function gate(){const reason=busy?'Checking resources…':submissionGate(preview,selected,Number($('[data-budget]').value));$('[data-submit]').disabled=!!reason;$('[data-message]').textContent=reason||(Number($('[data-budget]').value)<(preview?.gpus?.find(r=>r.key===selected)?.estimate.cost??0)?'This cap may stop the export early. Downloaded frames can be finished locally.':'');return reason}
  function paint(){
    if(!preview){$('[data-resources]').textContent='Refresh to check current availability, time and cost.';gate();return}
    $('[data-resources]').innerHTML=`${renderPreflightRows({checks:preview.checks})}
      <p>Account balance: ${formatCost(preview.balance?.balance)} · ${preview.live_pods?.length??0} pods currently billing</p>${(preview.live_pods??[]).map(p=>`<small>${esc(p.id)} · ${esc(p.status)} · ${formatCost(p.cost_per_hr)}/h</small><br>`).join('')}
      ${(preview.trajectory_dependencies??[]).length?`<p>Compact trajectory transfer: ${preview.trajectory_dependencies.reduce((n,r)=>n+r.frames.length,0)} selected source frames, including playback preparation and interpolation neighbors. DNA coordinates and shared topology are uploaded; full trajectory files stay local.</p>`:''}
      <p>Local free space: ${(preview.storage_free_bytes/1e9).toFixed(1)} GB. No network volume is required; frames are copied back to this machine.</p>
      <div class="cloud-gpu-list" role="group" aria-label="Available GPUs"><div class="cloud-gpu-grid cloud-gpu-heading"><span>GPU / memory / stock</span><span>Rate</span><span>Estimated time / speed vs local</span><span>Estimated cost / allowance</span></div>
      ${preview.gpus.map(row=>{const badge=stockBadge(row.available);return `<button type="button" class="cloud-gpu-grid ${selected===row.key?'selected':''}" data-gpu="${esc(row.key)}" aria-pressed="${selected===row.key}" ${row.available?'':'disabled'}><span>${esc(row.label)} · ${row.vram_gb} GB<br><small style="color:${badge.color}">${badge.text}</small></span><span>${formatCost(row.rate)}/h</span><span>${formatRelaxTime(row.estimate.hours)}<br><small>${row.estimate.relative_speed?`${row.estimate.relative_projected?'~':''}${row.estimate.relative_speed.toFixed(2)}× local rendering speed${row.estimate.relative_projected?' (projected)':''}`:'Relative speed uncalibrated'}</small></span><span>${formatCost(row.estimate.cost)} / ${formatCost(row.estimate.planning_cost)}<br><small title="${esc(row.estimate.basis??'')}">${row.estimate.calibrated?`Measured · ${row.estimate.measured_frames??'?'} frames`:row.estimate.projected?'Projected':'Provisional'}</small></span></button>`}).join('')}</div>
      <p>Matching active streaming exports use observed wall-clock throughput, including preparation waits. Completed references use measured frame times for matching workloads and GPUs. Relative speed compares medians over overlapping frames against your local GPU. Held frames that reuse an image can lower the median; other animation frames may take longer. Unmeasured combinations use separate provisional RTX 4090 references for dedicated non-EM and EM rendering; concurrent preparation and rendering use the slower stage. A faster rendering rate does not include cloud startup or transfer time. Allowance includes a 3× provisional margin (1.5× for matching measured or live throughput); the spending cap is a separate hard limit. Setup and disk billing are included approximately.</p>`
    for(const row of dialog.querySelectorAll('[data-gpu]'))row.onclick=()=>{selected=row.dataset.gpu;paint()}
    gate()
  }
  function invalidate(){generation++;preview=null;requestId=null;paint()}
  async function refresh(){
    const current=++generation;busy=true;preview=null;gate()
    try{
      if(!spec)throw new Error('Open a design and select an animation first.')
      // Native OptiX scenes the dedicated package supports use the compiled renderer on the pod too.
      const localArgs=getLocalArgs?.()
      const renderer=localArgs?.animation?backendRenderer({...localArgs,options:{...localArgs.options,format:$('[data-format]').value}}):'session'
      const input={...spec,local_device:localVideoDevice(),start_frame:Number($('[data-start]').value),frame_count:Number($('[data-count]').value),format:$('[data-format]').value,renderer}
      const result=await api('/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)})
      if(current!==generation||disposed)return
      preview=result;selected=result.gpus.find(r=>r.key===selected&&r.available)?.key??result.gpus.find(r=>r.available)?.key
      requestId=crypto.randomUUID().replaceAll('-','');busy=false;paint()
    }catch(error){if(current!==generation)return;busy=false;preview=null;paint();$('[data-message]').textContent=error.message}
  }
  async function jobs(){
    if(pollInFlight)return
    pollInFlight=true
    const version=++pollVersion
    const localArgs=getLocalArgs?.();if(localArgs?.animation)nativeRange.describe(localArgs)
    try{const {jobs:rows}=await api('');if(disposed||version!==pollVersion)return
      rowsCache=rows
      history.update(rows)
      const visible=rows.filter(j=>!jobProgress(j).terminal)
      if(visible.some(j=>j.source==='dedicated'||j.source==='backend')){
        if(!releaseNativePreview){
          const releaseTrace=localArgs?.photoRenderer.holdTracePreview?.(),releaseMedia=holdMediaExport()
          releaseNativePreview=()=>{releaseTrace?.();releaseMedia()}
        }
      }
      else {releaseNativePreview?.();releaseNativePreview=null}
      paintJobs()
    }catch(error){if(!disposed)$('[data-jobs]').textContent=error.message}
    finally{pollInFlight=false}
  }
  async function action(event){
    const node=event.target.closest('[data-stop],[data-resume],[data-local]');if(!node)return
    node.disabled=true
    if(node.dataset.stop===localJobId)cancelLocal?.()
    try{await api(`/${node.dataset.stop??node.dataset.resume??node.dataset.local}/${node.dataset.stop?'cancel':node.dataset.local?'finish-local':'resume'}`,{method:'POST'});await jobs()}
    catch(error){node.closest('.cloud-job').querySelector('[data-job-error]').textContent=error.message;node.disabled=false}
  }
  jobHost.addEventListener('click',action);history.element.addEventListener('click',action)
  async function open(){
    dialog.showModal();await jobs()
    try{spec=await getSpec();$('[data-start]').value=spec.start_frame??0;$('[data-count]').value=spec.frame_count;$('[data-format]').value=spec.format==='webm'?'webm':'mp4';$('.cloud-summary').textContent=`${spec.animation.name} · ${spec.width} × ${spec.height} · ${spec.fps} fps · ${spec.appearance?.pathTracing===false?'Raster':`Native OptiX, ${spec.appearance?.pathTraceSamples??16} samples`}${spec.em?` · EM ${spec.em.wavelength_nm} nm`:''}`;await refresh()}
    catch(error){spec=null;preview=null;paint();$('[data-message]').textContent=error.message}
  }
  $('[data-submit]').onclick=async()=>{
    if(gate())return
    busy=true;gate()
    try{await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({quote_id:preview.quote_id,request_id:requestId,gpu:selected,budget_usd:Number($('[data-budget]').value)})});preview=null;busy=false;paint();dialog.close();await jobs()}
    catch(error){busy=false;gate();$('[data-message]').textContent=error.message}
  }
  $('[data-cancel]').onclick=()=>dialog.close()
  dialog.addEventListener('close',()=>{generation++;busy=false})
  $('[data-refresh]').onclick=refresh
  for(const selector of ['[data-start]','[data-count]','[data-format]'])$(selector).addEventListener('input',invalidate)
  $('[data-budget]').addEventListener('input',gate)
  button.onclick=open
  void jobs();timer=setInterval(jobs,3000)
  return {open,updateLocalProgress(update,onCancel){liveProgress=update;cancelLocal=onCancel;paintJobs()},endLocalProgress(){liveProgress=null;cancelLocal=null;localJobId=null;void jobs()},renderLocal:async(args,render)=>{
    const range=nativeRange.read()
    // MP4/WebM render in a detached backend worker; the tab may close afterwards.
    if(usesBackendWorker(args.options?.format)){
      const job=await submitBackendVideo({args,getSpec,range,fetchImpl,localDevice:localVideoDevice()})
      localJob(job);void jobs();return {background:true,job}
    }
    if(range.start||range.count!=null)throw new Error('GIF renders in this tab. Clear the video frame range to render the full animation.')
    return withVideoHistory(args,render,{getSpec,fetchImpl,onChanged:jobs,onJob:localJob})
  },dispose(){disposed=true;releaseNativePreview?.();clearInterval(timer);generation++;history.dispose();historyAccess.remove();nativeRange.dispose();dialog.remove();button.remove();jobHost.remove()}}
}
