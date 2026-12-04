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
export const VIDEO_STAGES=[['preparing','Prepare'],['provisioning','Provision GPU'],['uploading','Upload'],['extracting','Unpack'],['installing','Setup'],['starting','Start renderer'],['em_analysis','EM analysis'],['rendering','Render'],['encoding','Encode'],['downloading','Download'],['retrieval_pending','Retrieve video'],['verifying','Verify'],['stopping','Stop pod']]
const clamp=x=>Math.max(0,Math.min(1,x||0))
export function jobProgress(job,now=Date.now()) {
  const done=job.completed_frames??0,total=job.frames??0,status=job.status
  const terminal=['completed','cancelled','failed','budget_exceeded'].includes(status)
  const measured=job.measured_frame_seconds??job.progress?.metrics?.frame_ms/1000
  const streamCount=job.progress?.completed_frames??0
  const streamCadence=job.progress?.streaming&&streamCount>=20&&job.created_at
    ? (job.pipeline_frame_seconds||(job.progress.updated_at-job.created_at)/streamCount) : 0
  const average=Math.max(measured||0,streamCadence||0)||job.estimate?.frame_seconds
  const transfer=job.transfer,partial=job.progress?.partial
  const frameFraction=clamp(partial?.frameFraction??0)
  const rendered=Math.max(done,job.rendered_frames??0)
  // Backend local jobs prepare the whole scene headlessly; that is a large share
  // of the work, so preparation owns the first part of the bar.
  const backendRanges={preparing:[0,.4],starting:[.4,.42],em_analysis:[.4,.42],rendering:[.42,.95],encoding:[.95,.97],verifying:[.97,.99]}
  const ranges=job.source==='backend'?backendRanges:{preparing:[0,.02],provisioning:[.02,.04],uploading:[.04,.09],extracting:[.09,.1],installing:[.1,.15],starting:[.15,.17],em_analysis:[.17,.2],rendering:[.2,.92],checkpointing:[.2,.92],encoding:[.92,.95],downloading:[.95,.98],verifying:[.98,.99],stopping:[.99,.999]}
  const [low,high]=ranges[status]??[0,0]
  const localFraction=['rendering','checkpointing'].includes(status)?clamp((rendered+frameFraction)/total):transfer?.total?clamp(transfer.done/transfer.total):job.source==='backend'&&status==='preparing'?frameFraction:0
  let fraction=status==='completed'?1:terminal ? .92*clamp(done/total):low+(high-low)*localFraction
  let eta='Completion estimate available after the first measured frame.'
  if(average>0&&!terminal){
    const seconds=average*Math.max(0,total-rendered-frameFraction)
    if(['rendering','checkpointing'].includes(status))eta=`Estimated completion ~${new Date(now+(seconds+30)*1000).toLocaleTimeString()} · ~${Math.max(1,Math.ceil(seconds/60))} min rendering left · ${average.toFixed(1)} s/frame average; ~30 s finishing allowance (uncalibrated)`
    else if(transfer?.bytes_per_second>0)eta=`Transfer ~${Math.ceil((transfer.total-transfer.done)/transfer.bytes_per_second)} s remaining`
    else if(['encoding','verifying','stopping'].includes(status))eta='Rendering complete; finishing time depends on encoding, verification and cleanup.'
    else eta=`Estimated completion ~${new Date(now+(seconds+300+30)*1000).toLocaleTimeString()} · ${measured?'measured rendering average':'provisional rendering reference'}, plus uncalibrated setup/finishing allowance`
    if(!measured)eta+=' · provisional until frames complete'
    if(streamCadence>0&&['rendering','checkpointing'].includes(status)){
      const remaining=average*Math.max(0,total-rendered)+30
      const rate=job.rate_usd_per_hour??job.quoted_rate
      const cost=rate>0?(job.spent_usd??0)+remaining/3600*(rate+(job.estimate?.disk_allowance_per_hour??.05)):null
      eta=`~${Math.ceil(remaining/60)} min remaining · ${average.toFixed(1)} s/frame observed pipeline throughput (includes preparation waits${job.pipeline_frame_seconds?'':'; startup included'})${cost!==null?` · projected total $${cost.toFixed(2)}`:''}`
    }
  }
  // Backend preparation: extrapolate from the prepared-frame fraction (the
  // native rendering estimate follows once frames are measured).
  // Measured from the first prepared frame, excluding the one-time trajectory
  // download and EM solve that precede per-frame preparation.
  const framesStartedAt=partial?.framesStartedAt??job.stage_started_at
  if(!terminal&&job.source==='backend'&&status==='preparing'&&frameFraction>=.02&&framesStartedAt){
    const elapsed=Math.max(0,now/1000-framesStartedAt),left=elapsed*(1-frameFraction)/frameFraction
    eta=`Graphics preparation ~${Math.max(1,Math.ceil(left/60))} min remaining · ${Math.round(frameFraction*100)}% prepared; rendering estimate follows`
  }
  if(!terminal&&transfer?.bytes_per_second>0)eta=`Transfer ~${Math.max(0,Math.ceil((transfer.total-transfer.done)/transfer.bytes_per_second))} s remaining`
  if(['stopping','termination_unconfirmed'].includes(status)&&done<total)eta='Stopping the worker; downloaded frames remain recoverable.'
  if(terminal)eta=status==='completed'?'Export complete.':`${done} verified frames saved on this machine; unfinished frames can be rendered locally.`
  if(terminal&&status!=='completed'&&job.source==='dedicated'&&!job.package_ready)eta='Graphics preparation stopped. Start a new render to prepare the frames again.'
  if(terminal&&status!=='completed'&&job.source==='backend')eta=job.native_package_retained?'Interrupted. Retry resumes from the prepared graphics package.':`${done} verified frames saved. Retry continues from saved progress.`
  if(terminal&&status!=='completed'&&job.source==='browser')eta='Local render stopped before completion. No completed video was saved.'
  if(status==='retrieval_pending')eta='The pod has stopped. NADOC will retry retrieving the saved cloud video automatically.'
  if(job.live_progress)fraction=clamp(job.live_progress.fraction)
  const title=VIDEO_STAGES.find(([key])=>key===status)?.[1]??({queued:'Queued',checkpointing:'Save checkpoint',budget_exceeded:'Budget reached',cancelled:'Cancelled',failed:'Failed',completed:'Complete'}[status]??status)
  const bytes=transfer?.total?` · ${(transfer.done/1e6).toFixed(1)} / ${(transfer.total/1e6).toFixed(1)} MB`:''
  const elapsed=job.stage_started_at&&!terminal?` · ${Math.max(0,Math.floor(now/1000-job.stage_started_at))} s in stage`:''
  return {fraction,text:`${job.execution_target==='local'?'Local · ':''}${title} · ${done}/${total} frames ${job.source==='browser'?'rendered':'saved'}${bytes}${elapsed}`,detail:job.live_progress?.text??[job.detail,partial?.detail?.replace(/^Frame \d+\/\d+ · /,'')].filter(Boolean).join(' · '),eta,terminal}
}

// ── Per-stage progress bars ─────────────────────────────────────────────────
// Each active job shows one bar per stage of its own pipeline. Trajectory and
// EM analysis bars appear only when the exported animation uses them.
export const STAGE_LABELS = Object.freeze({setup:'Setup',trajectory:'Trajectory',em:'EM analysis',prepare:'Prepare graphics',
  render:'Render',finish:'Encode & save'})
const CLOUD_STAGE={provisioning:'setup',uploading:'setup',extracting:'setup',installing:'setup',starting:'setup',
  em_analysis:'em',rendering:'render',checkpointing:'render',encoding:'finish',downloading:'finish',retrieval_pending:'finish',verifying:'finish',stopping:'finish'}

export function stagePlan(job) {
  if (Array.isArray(job.stage_plan) && job.stage_plan.length) return job.stage_plan.filter(k => STAGE_LABELS[k])
  if (job.source === 'backend') return [...(job.renderer === 'dedicated' ? ['prepare'] : []), 'render', 'finish']
  if (job.source === 'dedicated') return ['prepare', 'render', 'finish']
  if (job.source === 'browser') return ['render', 'finish']
  return ['setup', ...(job.em_wavelength || job.em_active ? ['em'] : []), 'render', 'finish']
}

function activeStage(job, plan) {
  const s = job.status, reported = job.progress?.stage
  if (job.source === 'backend' || job.source === 'dedicated') {
    if (['queued', 'preparing'].includes(s)) return plan.includes(reported) ? reported : plan[0]
    if (s === 'em_analysis') return plan.includes('em') ? 'em' : plan[0]
    if (['starting', 'rendering', 'checkpointing'].includes(s)) return 'render'
    return 'finish'
  }
  if (job.source === 'browser') return ['encoding', 'verifying'].includes(s) ? 'finish' : 'render'
  return CLOUD_STAGE[s] ?? plan[0]
}

const ratio = (part) => part?.total > 0 ? clamp(part.done / part.total) : null

/** `[{key,label,fraction|null,state,count}]`; null fraction = indeterminate. */
export function jobStages(job) {
  const plan = stagePlan(job), frames = job.frames ?? 0
  if (job.status === 'completed') return plan.map(key => ({key, label:STAGE_LABELS[key], fraction:1, state:'done', count:''}))
  const current = activeStage(job, plan), index = Math.max(0, plan.indexOf(current))
  const stages = job.progress?.stages ?? {}, partial = job.progress?.partial
  const rendered = Math.max(job.completed_frames ?? 0, job.rendered_frames ?? 0)
  return plan.map((key, i) => {
    const label = STAGE_LABELS[key]
    if (i < index) return {key, label, fraction:1, state:'done', count:''}
    if (i > index) return {key, label, fraction:0, state:'pending', count:''}
    let fraction = null, count = ''
    if (key === 'trajectory' || key === 'em') {
      fraction = ratio(stages[key]); if (stages[key]?.total) count = `${stages[key].done}/${stages[key].total}`
    } else if (key === 'prepare') {
      const f = clamp(partial?.frameFraction ?? 0)
      fraction = job.status === 'queued' ? null : f
      if (frames) count = `${Math.round(f * frames)}/${frames}`
    } else if (key === 'render') {
      const live = job.live_progress ? clamp(job.live_progress.fraction) : null
      fraction = live ?? (frames ? clamp((rendered + (['rendering','checkpointing'].includes(job.status) ? clamp(partial?.frameFraction ?? 0) : 0)) / frames) : null)
      if (frames) count = `${rendered}/${frames}`
    } else if (key === 'setup' && job.transfer?.total) {
      fraction = clamp(job.transfer.done / job.transfer.total)
    }
    return {key, label, fraction, state:'active', count}
  })
}

/** One short line: remaining time when it can be estimated. */
export function stageEta(job, now = Date.now()) {
  if(job.status==='retrieval_pending')return 'Waiting to retrieve saved cloud video'
  if (['completed','cancelled','failed','budget_exceeded'].includes(job.status)) return ''
  const partial = job.progress?.partial, frames = job.frames ?? 0
  const rendered = Math.max(job.completed_frames ?? 0, job.rendered_frames ?? 0)
  const average = job.measured_frame_seconds ?? job.progress?.metrics?.frame_ms / 1000
  const minutes = s => `~${Math.max(1, Math.ceil(s / 60))} min left`
  if (['rendering','checkpointing'].includes(job.status) && average > 0 && frames)
    return minutes(average * Math.max(0, frames - rendered - clamp(partial?.frameFraction ?? 0)))
  const f = clamp(partial?.frameFraction ?? 0), start = partial?.framesStartedAt ?? job.stage_started_at
  if (job.status === 'preparing' && f >= .02 && start) return `${minutes(Math.max(0, now / 1000 - start) * (1 - f) / f)} to prepare`
  if (job.transfer?.bytes_per_second > 0 && job.transfer.total) return `~${Math.ceil((job.transfer.total - job.transfer.done) / job.transfer.bytes_per_second)} s transfer`
  return ''
}
