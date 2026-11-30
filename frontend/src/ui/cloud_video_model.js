export const escapeHTML = value => String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export function submissionGate(preview, gpu, budget) {
  if(!preview?.ok)return 'Resolve the account and SSH checks before submitting.'
  const row=preview.gpus?.find(r=>r.key===gpu)
  if(!row?.available)return 'Select an available GPU.'
  if(!Number.isFinite(budget)||budget<=0)return 'Enter a positive spending cap.'
  const minimum=(row.rate+(row.estimate.disk_allowance_per_hour??.05))*7/60
  if(budget<minimum)return `The spending cap is below the startup/shutdown minimum ($${minimum.toFixed(2)}).`
  if(budget>(preview.balance?.balance??0))return 'The spending cap exceeds the account balance.'
  if(row.estimate.storage_bytes>preview.storage_free_bytes*.8)return 'Insufficient local space for recoverable frames.'
  return ''
}
export const VIDEO_STAGES=[['preparing','Prepare'],['provisioning','Provision GPU'],['uploading','Upload'],['extracting','Unpack'],['installing','Setup'],['starting','Start renderer'],['em_analysis','EM analysis'],['rendering','Render'],['encoding','Encode'],['downloading','Download'],['verifying','Verify'],['stopping','Stop pod']]
const clamp=x=>Math.max(0,Math.min(1,x||0))
export function jobProgress(job,now=Date.now()) {
  const done=job.completed_frames??0,total=job.frames??0,status=job.status
  const terminal=['completed','cancelled','failed','budget_exceeded'].includes(status)
  const measured=job.measured_frame_seconds??job.progress?.metrics?.frame_ms/1000
  const average=measured||job.estimate?.frame_seconds
  const transfer=job.transfer,partial=job.progress?.partial
  const frameFraction=clamp(partial?.frameFraction??0)
  const rendered=Math.max(done,job.rendered_frames??0)
  const ranges={preparing:[0,.02],provisioning:[.02,.04],uploading:[.04,.09],extracting:[.09,.1],installing:[.1,.15],starting:[.15,.17],em_analysis:[.17,.2],rendering:[.2,.92],checkpointing:[.2,.92],encoding:[.92,.95],downloading:[.95,.98],verifying:[.98,.99],stopping:[.99,.999]}
  const [low,high]=ranges[status]??[0,0]
  const localFraction=['rendering','checkpointing'].includes(status)?clamp((rendered+frameFraction)/total):transfer?.total?clamp(transfer.done/transfer.total):0
  let fraction=status==='completed'?1:terminal ? .92*clamp(done/total):low+(high-low)*localFraction
  let eta='Completion estimate available after the first measured frame.'
  if(average>0&&!terminal){
    const seconds=average*Math.max(0,total-rendered-frameFraction)
    if(['rendering','checkpointing'].includes(status))eta=`Estimated completion ~${new Date(now+(seconds+30)*1000).toLocaleTimeString()} · ~${Math.max(1,Math.ceil(seconds/60))} min rendering left · ${average.toFixed(1)} s/frame average; ~30 s finishing allowance (uncalibrated)`
    else if(transfer?.bytes_per_second>0)eta=`Transfer ~${Math.ceil((transfer.total-transfer.done)/transfer.bytes_per_second)} s remaining`
    else if(['encoding','verifying','stopping'].includes(status))eta='Rendering complete; finishing time depends on encoding, verification and cleanup.'
    else eta=`Estimated completion ~${new Date(now+(seconds+300+30)*1000).toLocaleTimeString()} · ${measured?'measured rendering average':'provisional rendering reference'}, plus uncalibrated setup/finishing allowance`
    if(!measured)eta+=' · provisional until frames complete'
  }
  if(!terminal&&transfer?.bytes_per_second>0)eta=`Transfer ~${Math.max(0,Math.ceil((transfer.total-transfer.done)/transfer.bytes_per_second))} s remaining`
  if(['stopping','termination_unconfirmed'].includes(status)&&done<total)eta='Stopping the worker; downloaded frames remain recoverable.'
  if(terminal)eta=status==='completed'?'Export complete.':`${done} verified frames saved on this machine; unfinished frames can be rendered locally.`
  if(terminal&&status!=='completed'&&job.source==='dedicated'&&!job.package_ready)eta='Graphics preparation stopped. Start a new render to prepare the frames again.'
  if(terminal&&status!=='completed'&&job.source==='browser')eta='Local render stopped before completion. No completed video was saved.'
  if(job.live_progress)fraction=clamp(job.live_progress.fraction)
  const title=VIDEO_STAGES.find(([key])=>key===status)?.[1]??({checkpointing:'Save checkpoint',budget_exceeded:'Budget reached',cancelled:'Cancelled',failed:'Failed',completed:'Complete'}[status]??status)
  const bytes=transfer?.total?` · ${(transfer.done/1e6).toFixed(1)} / ${(transfer.total/1e6).toFixed(1)} MB`:''
  const elapsed=job.stage_started_at&&!terminal?` · ${Math.max(0,Math.floor(now/1000-job.stage_started_at))} s in stage`:''
  return {fraction,text:`${job.execution_target==='local'?'Local · ':''}${title} · ${done}/${total} frames ${job.source==='browser'?'rendered':'saved'}${bytes}${elapsed}`,detail:job.live_progress?.text??[job.detail,partial?.detail?.replace(/^Frame \d+\/\d+ · /,'')].filter(Boolean).join(' · '),eta,terminal}
}
