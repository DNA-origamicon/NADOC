import {escapeHTML as esc,jobProgress,jobStages,stageEta} from './cloud_video_model.js'
import {formatCost} from './runpod_gpu_options.js'

/** Active jobs: one compact bar per pipeline stage, no narrative text. */
export function stageBars(job) {
  return `<div class="video-job-stages">${jobStages(job).map(s=>{
    const value=s.fraction==null&&s.state==='active'?'':` value="${s.fraction??0}"`
    return `<div class="video-job-step" data-stage="${s.key}" data-state="${s.state}"><span class="video-job-step-label">${esc(s.label)}</span><span class="video-job-step-count">${esc(s.count)}</span><progress max="1"${value} aria-label="${esc(s.label)} progress"></progress></div>`
  }).join('')}</div>`
}

export function videoJobCard(job,{history=false}={}) {
  const p=jobProgress(job),base=`/api/video-jobs/${encodeURIComponent(job.id)}`
  if(!p.terminal){
    const cost=job.execution_target==='local'?'':`<small>${esc(job.gpu)} · ${formatCost(job.rate_usd_per_hour??job.quoted_rate)}/h${job.budget_usd?` · spend ${formatCost(job.spent_usd)} / cap ${formatCost(job.budget_usd)}`:''}</small>`
    return `<section class="cloud-job" ${job.live_progress?'data-live':''} data-job="${esc(job.id)}"><div class="video-job-head"><strong>${esc(job.name)}</strong><span class="video-job-eta">${esc(stageEta(job))}</span></div>
    ${stageBars(job)}<div data-job-error role="status">${esc(job.error??'')}</div>${cost}
    ${job.durable_storage?`<div class="video-job-offline">${job.remote_supervisor_ready?'Remote supervision active · this computer can disconnect.':'Keep this computer awake until remote supervision is active.'}</div>`:''}
    <div class="video-job-actions"><button class="btn btn--danger" data-stop="${esc(job.id)}">Cancel</button>${history?`<button class="btn" data-preview="${esc(job.id)}" ${job.preview_busy||(job.preview_available_frames??0)<=(job.preview_frames??0)?'disabled':''}>${job.preview_busy?'Preparing video…':'Preview so far'}</button>${job.preview_frames?`<button class="btn" data-preview-play="${esc(job.id)}">Play preview (${job.preview_frames} frames)</button>`:''}`:''}</div></section>`
  }
  const metadata=[job.design_name,new Date(job.created_at*1000).toLocaleString(),job.width?`${job.width} × ${job.height}`:null,
    job.duration?`${Number(job.duration).toFixed(2)} s`:null,job.format?.toUpperCase(),job.render_backend,
    job.em_wavelength?`EM ${job.em_wavelength} nm`:job.em_active?'EM field':'EM off'].filter(Boolean).join(' · ')
  const completed=job.status==='completed'&&job.has_video!==false
  return `<section class="cloud-job" ${job.live_progress?'data-live':''} data-job="${esc(job.id)}"><strong>${esc(job.name)}</strong>${history?`<div>${esc(metadata)}</div>${job.has_thumbnail?`<img class="video-thumbnail" src="${base}/thumbnail" alt="${esc(job.name)} preview" loading="lazy">`:''}`:''}
    <div class="video-job-stage">${esc(p.text)}</div>${!p.terminal?`<progress aria-label="Export progress" max="1" value="${p.fraction}"></progress>`:''}
    <div class="video-job-detail">${esc(p.detail)}</div><div class="video-job-eta">${esc(p.eta)}</div><div data-job-error role="status">${esc(job.error??job.library_warning??'')}</div>
    <small>${job.execution_target==='local'?`${esc(job.render_device??'Local GPU')} · no additional cloud charges`:`${esc(job.gpu)} · ${formatCost(job.rate_usd_per_hour??job.quoted_rate)}/h`}${job.budget_usd?` · cloud spend ${job.spend_estimated?'~':''}${formatCost(job.spent_usd)} / cap ${formatCost(job.budget_usd)}`:''}</small>
    <div class="video-job-actions">${completed?`${history?`<button class="btn" data-play="${esc(job.id)}">Play</button>`:''}<a class="btn" href="${base}/download" download="${esc(job.filename??'video')}">Download ${esc(job.format?.toUpperCase())}</a>${history?`<button class="btn" data-folder="${esc(job.id)}">Open folder</button>`:''}`:!p.terminal?`<button class="btn btn--danger" data-stop="${esc(job.id)}">Cancel</button>`:!job.pod_id&&job.source!=='browser'&&(job.source!=='dedicated'||job.package_ready)?`<button class="btn" data-local="${esc(job.id)}">${job.source==='backend'?'Retry':'Finish locally'}</button>${job.budget_usd-(job.spent_usd??0)>((job.quoted_rate??0)+.05)*7/60?`<button class="btn" data-resume="${esc(job.id)}">Resume within remaining cap</button>`:''}`:''}
    ${history&&!completed&&job.source!=='browser'?`<button class="btn" data-preview="${esc(job.id)}" ${job.preview_busy||(job.preview_available_frames??0)<=(job.preview_frames??0)?'disabled':''}>${job.preview_busy?'Preparing video…':'Preview so far'}</button>${job.preview_frames?`<button class="btn" data-preview-play="${esc(job.id)}">Play preview (${job.preview_frames} frames)</button>`:''}`:''}
    ${history&&p.terminal&&!completed?`<button class="btn" data-folder="${esc(job.id)}">Open folder</button>${job.source!=='browser'?`<button class="btn" data-download-preview="${esc(job.id)}" ${job.preview_busy||!Math.max(job.preview_available_frames??0,job.preview_frames??0)?'disabled':''}>Download video so far</button>`:''}`:''}
    ${history&&p.terminal?`<button class="btn btn--ghost" data-hide="${esc(job.id)}">Remove from history</button>${completed?`<button class="btn btn--danger" data-delete="${esc(job.id)}">Delete video</button>`:''}`:''}</div></section>`
}

/** Uses a native dialog with NADOC modal tokens and a footer that never scrolls. */
export function initVideoHistory({anchor,api,refresh}) {
  const button=document.createElement('button');button.id='photo-video-history-btn';button.className=anchor.className;button.textContent='View/Download Videos';anchor.after(button)
  const dialog=document.createElement('dialog');dialog.className='cloud-video video-history modal modal--xl';dialog.setAttribute('aria-label','View/Download Videos')
  dialog.innerHTML=`<header class="modal__header"><span class="modal__title">Video history</span></header><div class="modal__body">
    <details><summary>Saved video directory</summary><p>New completed videos are saved on the machine running NADOC. Existing videos stay in their current folders.</p><label>Directory<input data-directory class="input" type="text"></label><button class="btn" data-save-directory>Apply directory</button></details>
    <div data-player></div><div data-history-list></div><p data-history-error role="status"></p>
    <div data-delete-review hidden><p>Delete this video file permanently? Removing it from history alone keeps the file.</p><button class="btn" data-keep>Keep video</button><button class="btn btn--danger" data-confirm-delete>Delete video permanently</button></div>
    </div><footer class="modal__actions"><button class="btn btn--ghost" data-close>Close</button></footer>`
  document.body.append(dialog)
  const $=s=>dialog.querySelector(s)
  const previewBusy=new Set(), previewCounts=new Map()
  let rows=[],pendingDelete=null,playing=null,disposed=false
  function paint(){if(dialog.open)$('[data-history-list]').innerHTML=rows.length?rows.map(j=>videoJobCard({...j,preview_busy:previewBusy.has(j.id),preview_frames:Math.max(j.preview_frames??0,previewCounts.get(j.id)??0)},{history:true})).join(''):'No rendered videos yet.'}
  async function open(){dialog.showModal();paint();try{const value=await api('/settings');if(disposed)return;$('[data-directory]').value=value.directory;await refresh()}catch(e){$('[data-history-error]').textContent=e.message}}
  function closePlayer(){const video=$('video');if(video){video.pause();video.removeAttribute('src');video.load()}$('[data-player]').replaceChildren();playing=null}
  function showPreview(id,count){
    closePlayer();playing=id
    const player=document.createElement('video');player.className='video-history-player'
    player.controls=true;player.preload='metadata';player.src=`/api/video-jobs/${encodeURIComponent(id)}/preview?frames=${count}`
    $('[data-player]').append(player);player.scrollIntoView?.({block:'nearest'})
  }
  dialog.addEventListener('close',()=>{closePlayer();pendingDelete=null;$('[data-delete-review]').hidden=true})
  $('[data-close]').onclick=()=>dialog.close();button.onclick=open
  $('[data-save-directory]').onclick=async()=>{try{await api('/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({directory:$('[data-directory]').value})});$('[data-history-error]').textContent='Directory saved for future videos.'}catch(e){$('[data-history-error]').textContent=e.message}}
  dialog.addEventListener('click',async event=>{
    const node=event.target.closest('[data-play],[data-preview],[data-preview-play],[data-download-preview],[data-folder],[data-hide],[data-delete]');if(!node)return
    const id=node.dataset.play??node.dataset.preview??node.dataset.previewPlay??node.dataset.downloadPreview??node.dataset.folder??node.dataset.hide??node.dataset.delete
    try{
      if(node.dataset.preview||node.dataset.downloadPreview){
        if(previewBusy.has(id))return
        previewBusy.add(id);paint();$('[data-history-error]').textContent=''
        try{
          const result=await api(`/${id}/preview${node.dataset.downloadPreview?'?full_resolution=true':''}`,{method:'POST'})
          if(!node.dataset.downloadPreview)previewCounts.set(id,result.preview_frames)
          if(!disposed&&dialog.open){
            if(node.dataset.downloadPreview){
              const link=document.createElement('a');link.href=`/api/video-jobs/${encodeURIComponent(id)}/preview?download=true&full_resolution=true`;link.download='';link.click()
            }else showPreview(id,result.preview_frames)
          }
          await refresh()
        }finally{previewBusy.delete(id);if(!disposed)paint()}
      }else if(node.dataset.previewPlay){showPreview(id,previewCounts.get(id)??rows.find(j=>j.id===id)?.preview_frames)}
      else if(node.dataset.play){
        if(playing===id)return
        closePlayer();playing=id
        const job=rows.find(j=>j.id===id),player=document.createElement(job.format==='gif'?'img':'video')
        player.className='video-history-player';player.src=`/api/video-jobs/${encodeURIComponent(id)}/play`
        if(job.format!=='gif'){player.controls=true;player.preload='metadata'}else player.alt=job.name
        $('[data-player]').append(player);player.scrollIntoView?.({block:'nearest'})
      }else if(node.dataset.delete){pendingDelete=id;$('[data-delete-review]').hidden=false;$('[data-delete-review]').scrollIntoView?.({block:'nearest'})}
      else{await api(`/${id}/${node.dataset.folder?'open-folder':'hide'}`,{method:'POST'});if(node.dataset.hide&&playing===id)closePlayer();await refresh()}
    }catch(e){$('[data-history-error]').textContent=e.message}
  })
  $('[data-keep]').onclick=()=>{pendingDelete=null;$('[data-delete-review]').hidden=true}
  $('[data-confirm-delete]').onclick=async()=>{if(!pendingDelete)return;try{const id=pendingDelete;await api(`/${id}/video`,{method:'DELETE'});if(playing===id)closePlayer();pendingDelete=null;$('[data-delete-review]').hidden=true;await refresh()}catch(e){$('[data-history-error]').textContent=e.message}}
  return {button,element:dialog,open,update(value){rows=value;paint()},dispose(){disposed=true;closePlayer();dialog.remove();button.remove()}}
}
