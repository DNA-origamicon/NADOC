// @vitest-environment jsdom
import {describe,it,expect,vi,afterEach} from 'vitest'
import {initCloudVideo} from './cloud_video.js'
import {submissionGate,jobProgress,escapeHTML} from './cloud_video_model.js'
const preview={ok:true,quote_id:'a'.repeat(32),checks:[],gpus:[{key:'4090',label:'RTX 4090',available:true,rate:.89,vram_gb:24,estimate:{cost:.2,planning_cost:.6,hours:.2,storage_bytes:100}}],balance:{balance:10},storage_free_bytes:10000,live_pods:[]}
let ui
const tick=async()=>{for(let i=0;i<5;i++)await Promise.resolve()}
afterEach(()=>{ui?.dispose();document.body.innerHTML='';vi.restoreAllMocks()})
describe('cloud video review',()=>{
 it('gates budget, availability and storage and escapes names',()=>{
  expect(submissionGate(preview,'4090',1)).toBe('')
  expect(submissionGate(preview,'4090',.1)).toMatch(/below/)
  expect(submissionGate(preview,'other',1)).toMatch(/available/)
  expect(submissionGate({...preview,storage_free_bytes:1},'4090',1)).toMatch(/space/)
  expect(escapeHTML('<img>')).toBe('&lt;img&gt;')
  expect(jobProgress({status:'rendering',frames:3,completed_frames:1,progress:{metrics:{frame_ms:60000}}}).eta).toMatch(/2 min/)
 })
 it('cancel review never submits, submit freezes reviewed quote, double click is guarded',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true}
  HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
  const calls=[]
  const fetchImpl=vi.fn(async(path,options)=>{calls.push([path,options]);return {ok:true,json:async()=>path.endsWith('/preview')?preview:options?.method==='POST'?{id:'job'}:{jobs:[]}}})
  const getSpec=()=>({animation:{name:'animation 1'},width:1920,height:1080,fps:30,frame_count:3,format:'mp4'})
  ui=initCloudVideo({getSpec,fetchImpl});await ui.open()
  expect(document.querySelector('[data-submit]').disabled).toBe(false)
  document.querySelector('[data-cancel]').click()
  expect(calls.filter(([p,o])=>p==='/api/video-jobs'&&o?.method==='POST')).toHaveLength(0)
  await ui.open();document.querySelector('[data-submit]').click();document.querySelector('[data-submit]').click();await tick()
  const submits=calls.filter(([p,o])=>p==='/api/video-jobs'&&o?.method==='POST')
  expect(submits).toHaveLength(1)
  expect(document.querySelector('dialog').open).toBe(false)
  expect(JSON.parse(submits[0][1].body)).toMatchObject({quote_id:preview.quote_id,gpu:'4090',budget_usd:3})
 })
 it('editing the frame range invalidates the quote',async()=>{
  HTMLDialogElement.prototype.showModal=function(){this.open=true}
  ui=initCloudVideo({getSpec:()=>({animation:{},frame_count:3}),fetchImpl:async p=>({ok:true,json:async()=>p.endsWith('/preview')?preview:{jobs:[]}})})
  await ui.open();document.querySelector('[data-count]').dispatchEvent(new Event('input'))
  expect(document.querySelector('[data-submit]').disabled).toBe(true)
 })
})

it('refreshes job status after cancel without shadowing the polling function',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 let cancelled=false
 const fetchImpl=async(path,options)=>({ok:true,json:async()=>{
  if(path.endsWith('/cancel')){cancelled=true;return {}}
  if(path.endsWith('/preview'))return preview
  return {jobs:[{id:'a'.repeat(32),name:'job',status:cancelled?'cancelled':'rendering',frames:3,completed_frames:1,format:'mp4',budget_usd:1}]}
 }})
 ui=initCloudVideo({getSpec:()=>({animation:{},frame_count:3}),fetchImpl});await ui.open()
 document.querySelector('#photo-video-history-btn').click();await tick()
 document.querySelector('[data-stop]').click();await tick();await tick()
 expect(document.querySelector('[data-history-list]').textContent).toContain('Cancelled')
 expect(document.querySelector('[data-message]').textContent).not.toContain('not a function')
})

it('shows stage bytes, averaged ETA and local recovery after budget exhaustion',async()=>{
 const p=jobProgress({status:'uploading',frames:3,completed_frames:0,transfer:{done:5e6,total:10e6,bytes_per_second:1e6}})
 expect(p.text).toContain('5.0 / 10.0 MB');expect(p.fraction).toBeGreaterThan(.04)
 expect(jobProgress({status:'rendering',frames:10,completed_frames:2,measured_frame_seconds:30},0).eta).toContain('30.0 s/frame average')
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 const calls=[]
 ui=initCloudVideo({getSpec:()=>({animation:{},frame_count:3}),fetchImpl:async(path,options)=>{calls.push([path,options]);return {ok:true,json:async()=>path.endsWith('/preview')?preview:{jobs:[{id:'a'.repeat(32),name:'budget job',status:'budget_exceeded',frames:3,completed_frames:1,budget_usd:1,spent_usd:1}]}}}})
 await ui.open();document.querySelector('dialog').open=false;document.querySelector('#photo-video-history-btn').click();await tick();expect(document.querySelector('[data-history-list]').textContent).toContain('1/3 frames saved')
 expect(document.querySelector('[data-resume]')).toBeNull()
 document.querySelector('[data-local]').click();await tick()
 expect(calls.some(([path,options])=>path.endsWith('/finish-local')&&options.method==='POST')).toBe(true)
})

it('polls persisted jobs with the dialog closed and stops polling on disposal',async()=>{
 vi.useFakeTimers()
 document.body.innerHTML='<div id="tab-content-photo"><button id="export" class="pxr-btn">Export</button></div>'
 const fetchImpl=vi.fn(async()=>({ok:true,json:async()=>({jobs:[{id:'a'.repeat(32),name:'running export',status:'rendering',frames:35,completed_frames:10,format:'mp4'}]})}))
 try{
  ui=initCloudVideo({anchor:document.getElementById('export'),getSpec:()=>({}),fetchImpl});await tick()
  expect(document.querySelector('#tab-content-photo [data-jobs]').textContent).toContain('running export')
  expect(document.querySelector('[data-stop]').classList.contains('btn--danger')).toBe(true)
  expect(document.querySelector('#photo-runpod-export-btn').className).toBe('pxr-btn')
  await vi.advanceTimersByTimeAsync(3000);expect(fetchImpl).toHaveBeenCalledTimes(2)
  ui.dispose();await vi.advanceTimersByTimeAsync(3000);expect(fetchImpl).toHaveBeenCalledTimes(2)
 }finally{vi.useRealTimers()}
})
it('holds native tracing preview during a background job and releases it on completion',async()=>{
 let active=true;const release=vi.fn(),holdTracePreview=vi.fn(()=>release)
 const args={animation:{keyframes:[]},options:{format:'mp4'},photoRenderer:{getSettings:()=>({pathTracing:true,pathTraceExportBackend:'optix'}),holdTracePreview}}
 ui=initCloudVideo({getSpec:()=>({}),getLocalArgs:()=>args,fetchImpl:async()=>({ok:true,json:async()=>({jobs:active?[{id:'a'.repeat(32),source:'dedicated',status:'rendering',frames:2,completed_frames:0}]:[]})})})
 await tick();expect(holdTracePreview).toHaveBeenCalledOnce()
 active=false;await ui.open();expect(release).toHaveBeenCalledOnce()
})
it('keeps video history available when Appearance controls are disabled',async()=>{
 document.body.innerHTML='<div id="tab-content-photo"><fieldset disabled><button id="local">Render locally</button></fieldset></div>'
 ui=initCloudVideo({anchor:document.getElementById('local'),getSpec:()=>({}),fetchImpl:async()=>({ok:true,json:async()=>({jobs:[]})})})
 expect(document.getElementById('photo-video-history-btn').closest('fieldset')).toBeNull()
 ui.dispose();expect(document.querySelector('#tab-content-photo > .pxr-col')).toBeNull()
})

it('uses live local preparation progress and reports transfer ETA before any rendered frame',()=>{
 const p=jobProgress({status:'preparing',source:'dedicated',execution_target:'local',frames:100,completed_frames:0,live_progress:{fraction:.35,text:'Preparing frame 35/100'}})
 expect(p.fraction).toBe(.35);expect(p.detail).toBe('Preparing frame 35/100')
 const transfer=jobProgress({status:'uploading',frames:100,transfer:{done:2e6,total:10e6,bytes_per_second:1e6}})
 expect(transfer.eta).toBe('Transfer ~8 s remaining')
})


it('shows validation messages without dumping the submitted molecular document',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 const message='Value error, Cloud export of trajectory or feature animation requires its portable dependencies; use local export for this animation'
 let invalid=true
 const fetchImpl=vi.fn(async path=>({ok:!path.endsWith('/preview')||!invalid,status:invalid?422:200,json:async()=>path.endsWith('/preview')?(invalid?{detail:[{loc:['body'],msg:message,type:'value_error',input:{document:{strands:'PRIVATE_DOCUMENT_PAYLOAD'.repeat(1000)}}}]}:preview):{jobs:[]}}))
 ui=initCloudVideo({getSpec:()=>({animation:{},frame_count:3}),fetchImpl});await ui.open()
 expect(document.querySelector('[data-message]').textContent).toBe(message)
 expect(document.querySelector('dialog').textContent).not.toContain('PRIVATE_DOCUMENT_PAYLOAD')
 expect(document.querySelector('[data-submit]').disabled).toBe(true)
 invalid=false;document.querySelector('[data-refresh]').click();await tick();await tick()
 expect(document.querySelector('[data-submit]').disabled).toBe(false)
 expect(document.querySelector('[data-message]').textContent).toBe('')
})

it('explains compact trajectory transfer while allowing a valid reviewed quote',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 ui=initCloudVideo({getSpec:()=>({animation:{},frame_count:3}),fetchImpl:async path=>({ok:true,json:async()=>path.endsWith('/preview')?{...preview,trajectory_dependencies:[{frames:[0,100,200],source_frames:5000}]}:{jobs:[]}})})
 await ui.open()
 expect(document.querySelector('[data-resources]').textContent).toContain('3 selected source frames')
 expect(document.querySelector('[data-resources]').textContent).toContain('full trajectory files stay local')
 expect(document.querySelector('[data-submit]').disabled).toBe(false)
})

it('streaming ETA uses elapsed pipeline throughput rather than render-only times',()=>{
 const job={status:'rendering',frames:2400,completed_frames:200,created_at:100,
   measured_frame_seconds:2.5,quoted_rate:.89,spent_usd:.25,
   progress:{streaming:true,completed_frames:200,updated_at:1100}}
 const result=jobProgress(job,1100000)
 expect(result.eta).toContain('5.0 s/frame observed pipeline throughput')
 expect(result.eta).toContain('184 min remaining')
 expect(result.eta).toContain('projected total $3.13')
 expect(jobProgress({...job,pipeline_frame_seconds:4},1100000).eta).toContain('4.0 s/frame')
})

it('explains automatic retrieval after the pod has stopped',()=>{
 const result=jobProgress({status:'retrieval_pending',frames:3,completed_frames:0})
 expect(result.text).toContain('Retrieve video')
 expect(result.eta).toContain('retry retrieving the saved cloud video automatically')
 expect(result.terminal).toBe(false)
})
