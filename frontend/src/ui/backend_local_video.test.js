// @vitest-environment jsdom
import {describe,it,expect,vi,afterEach} from 'vitest'
import {backendRenderRequest,backendRenderer,submitBackendVideo,usesBackendWorker} from './backend_local_video.js'
import {initCloudVideo} from './cloud_video.js'

const spec={document:{},animation:{name:'animation 1',keyframes:[{hold_duration_s:3}]},appearance:{},width:1280,height:720,fps:10,start_frame:0,frame_count:30,format:'mp4'}
const settings=(over={})=>({pathTracing:true,pathTraceExportBackend:'optix',...over})
const args=(over={},format='mp4')=>({photoRenderer:{getSettings:()=>settings(over)},options:{format},animation:{keyframes:[]},localContext:{document:{},scene:{traverseVisible(){}}}})

describe('backend local video request',()=>{
 it('restricts the reviewed spec to the frame range and marks it local',()=>{
  expect(backendRenderRequest(spec,{start:5,count:10},'dedicated','RTX')).toMatchObject({start_frame:5,frame_count:10,execution:'local',renderer:'dedicated',local_device:'RTX'})
  expect(backendRenderRequest(spec,{start:29,count:null})).toMatchObject({start_frame:29,frame_count:1,renderer:'session'})
  expect(()=>backendRenderRequest(spec,{start:30})).toThrow(/first frame/)
  expect(()=>backendRenderRequest(spec,{start:25,count:6})).toThrow(/frame count within 1–5/)
  expect(()=>backendRenderRequest(spec,{start:0,count:0})).toThrow(/frame count/)
 })
 it('uses the compiled renderer only when the dedicated package supports the scene',()=>{
  expect(backendRenderer(args())).toBe('dedicated')
  expect(backendRenderer(args({outline:true}))).toBe('session')
  expect(backendRenderer(args({pathTraceExportBackend:'webgl'}))).toBe('session')
  expect(usesBackendWorker('mp4')&&usesBackendWorker('webm')).toBe(true)
  expect(usesBackendWorker('gif')).toBe(false)
 })
 it('submits once and surfaces the server reason on refusal',async()=>{
  const fetchImpl=vi.fn(async(_path,options)=>({ok:true,json:async()=>({id:'j',body:JSON.parse(options.body)})}))
  const job=await submitBackendVideo({args:args(),getSpec:async()=>spec,range:{start:0,count:null},fetchImpl})
  expect(fetchImpl).toHaveBeenCalledWith('/api/video-jobs/local-render',expect.objectContaining({method:'POST'}))
  expect(job.body).toMatchObject({execution:'local',renderer:'dedicated',frame_count:30})
  const refused=async()=>({ok:false,json:async()=>({detail:'Another local video render is running.'})})
  await expect(submitBackendVideo({args:args(),getSpec:async()=>spec,range:{},fetchImpl:refused})).rejects.toThrow(/Another local video render/)
 })
})

describe('Appearance local export routing',()=>{
 let ui
 afterEach(()=>{ui?.dispose();document.body.innerHTML=''})
 it('MP4 submits a background job instead of rendering in the tab; GIF stays in the tab',async()=>{
  const calls=[]
  const fetchImpl=vi.fn(async(path,options)=>{calls.push([path,options?.method]);return {ok:true,json:async()=>path==='/api/video-jobs/local-render'?{id:'b'.repeat(32),name:'animation 1',status:'queued',source:'backend',frames:30,completed_frames:0}:{jobs:[]}}})
  const anchor=document.createElement('button');document.body.append(anchor)
  ui=initCloudVideo({anchor,getSpec:async()=>spec,fetchImpl})
  const render=vi.fn()
  const outcome=await ui.renderLocal(args(),render)
  expect(outcome.background).toBe(true)
  expect(render).not.toHaveBeenCalled()
  expect(calls.some(([p,m])=>p==='/api/video-jobs/local-render'&&m==='POST')).toBe(true)
  expect(document.querySelector('[data-jobs]').textContent).toContain('animation 1')
  await expect(ui.renderLocal(args({},'gif'),async()=>{throw new Error('tab exporter')})).rejects.toThrow(/tab exporter/)
 })
})

describe('backend job progress',()=>{
 it('preparation advances the bar and interruption offers a retry',async()=>{
  const {jobProgress}=await import('./cloud_video_model.js')
  const {videoJobCard}=await import('./video_history.js')
  const prep=f=>jobProgress({source:'backend',status:'preparing',frames:30,completed_frames:0,progress:{partial:{frameFraction:f}}}).fraction
  expect(prep(.5)).toBeCloseTo(.2);expect(prep(1)).toBeGreaterThan(prep(.1))
  expect(jobProgress({source:'backend',status:'rendering',frames:30,completed_frames:15}).fraction).toBeGreaterThan(.6)
  const failed={id:'c'.repeat(32),name:'v',source:'backend',status:'failed',frames:30,completed_frames:0,native_package_retained:true,execution_target:'local'}
  expect(jobProgress(failed).eta).toMatch(/prepared graphics package/)
  expect(videoJobCard(failed)).toContain('>Retry<')
 })
})

it('estimates remaining preparation from the prepared fraction',async()=>{
 const {jobProgress}=await import('./cloud_video_model.js')
 const now=1_000_000_000
 const p=jobProgress({source:'backend',status:'preparing',frames:90,completed_frames:0,stage_started_at:now/1000-300,
  detail:'Preparing frame 23/90 for Native OptiX · EM field ready for this trajectory frame.',progress:{partial:{frameFraction:.25}}},now)
 expect(p.eta).toMatch(/preparation ~15 min remaining · 25% prepared/)
 expect(p.detail).toContain('Preparing frame 23/90')
 expect(p.fraction).toBeCloseTo(.1)
})

it('labels queued jobs and never moves the bar backwards across backend stages',async()=>{
 const {jobProgress}=await import('./cloud_video_model.js')
 const base={source:'backend',frames:8,completed_frames:0}
 expect(jobProgress({...base,status:'queued'}).text).toMatch(/Queued/)
 const seq=[{status:'queued'},{status:'preparing',progress:{partial:{frameFraction:0}}},{status:'preparing',progress:{partial:{frameFraction:.5}}},
  {status:'preparing',progress:{partial:{frameFraction:1}}},{status:'starting'},{status:'rendering',completed_frames:4},{status:'encoding',completed_frames:8},{status:'verifying',completed_frames:8}]
 const bars=seq.map(s=>jobProgress({...base,...s}).fraction)
 for(let i=1;i<bars.length;i++)expect(bars[i]).toBeGreaterThanOrEqual(bars[i-1])
})

it('excludes the one-time warm-up from the preparation estimate',async()=>{
 const {jobProgress}=await import('./cloud_video_model.js')
 const now=1_000_000_000
 const p=jobProgress({source:'backend',status:'preparing',frames:8,completed_frames:0,stage_started_at:now/1000-250,
  progress:{partial:{frameFraction:.125,framesStartedAt:now/1000-20}}},now)
 expect(p.eta).toMatch(/~3 min remaining · 13% prepared/)
})
