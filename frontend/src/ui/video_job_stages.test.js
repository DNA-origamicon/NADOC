// @vitest-environment jsdom
import {describe,it,expect} from 'vitest'
import {jobStages,stagePlan,stageEta} from './cloud_video_model.js'
import {videoJobCard} from './video_history.js'

const backend=(over={})=>({id:'a'.repeat(32),name:'animation 1',source:'backend',renderer:'dedicated',frames:90,completed_frames:0,
  stage_plan:['trajectory','em','prepare','render','finish'],status:'preparing',...over})
const states=job=>Object.fromEntries(jobStages(job).map(s=>[s.key,[s.state,s.fraction==null?null:+s.fraction.toFixed(3),s.count]]))

describe('per-stage job bars',()=>{
 it('shows trajectory and EM bars only when the job plan includes them',()=>{
  expect(stagePlan(backend())).toEqual(['trajectory','em','prepare','render','finish'])
  expect(stagePlan(backend({stage_plan:undefined}))).toEqual(['prepare','render','finish'])
  expect(stagePlan({source:'runpod',em_wavelength:520})).toEqual(['setup','em','render','finish'])
  expect(stagePlan({source:'runpod'})).toEqual(['setup','render','finish'])
 })
 it('walks a backend trajectory-EM job through each stage with exact fractions',()=>{
  expect(states(backend({status:'queued'})).trajectory).toEqual(['active',null,''])
  expect(states(backend({progress:{stage:'trajectory',stages:{trajectory:{done:37,total:91}}}}))).toMatchObject({
   trajectory:['active',.407,'37/91'],em:['pending',0,''],render:['pending',0,'']})
  expect(states(backend({progress:{stage:'em',stages:{trajectory:{done:91,total:91},em:{done:45,total:91}}}}))).toMatchObject({
   trajectory:['done',1,''],em:['active',.495,'45/91'],prepare:['pending',0,'']})
  expect(states(backend({progress:{stage:'prepare',partial:{frameFraction:.25}}}))).toMatchObject({
   em:['done',1,''],prepare:['active',.25,'23/90']})
  expect(states(backend({status:'rendering',completed_frames:30,progress:{partial:{frameFraction:.5}}}))).toMatchObject({
   prepare:['done',1,''],render:['active',.339,'30/90'],finish:['pending',0,'']})
  expect(states(backend({status:'encoding',completed_frames:90})).finish).toEqual(['active',null,''])
  expect(Object.values(states(backend({status:'completed'}))).every(([s])=>s==='done')).toBe(true)
 })
 it('maps RunPod phases onto setup, EM, render and finish',()=>{
  const job={source:'runpod',frames:10,completed_frames:0,em_wavelength:520}
  expect(states({...job,status:'uploading',transfer:{done:5,total:10}}).setup).toEqual(['active',.5,''])
  expect(states({...job,status:'em_analysis'})).toMatchObject({setup:['done',1,''],em:['active',null,'']})
  expect(states({...job,status:'downloading',completed_frames:10})).toMatchObject({render:['done',1,''],finish:['active',null,'']})
 })
 it('renders one labelled bar per stage instead of narrative text',()=>{
  const html=videoJobCard(backend({detail:'Preparing frame 23/90 for Native OptiX · EM field ready',progress:{stage:'prepare',partial:{frameFraction:.25}}}))
  const host=document.createElement('div');host.innerHTML=html
  expect([...host.querySelectorAll('.video-job-step')].map(n=>n.dataset.stage)).toEqual(['trajectory','em','prepare','render','finish'])
  expect(host.querySelector('[data-stage="prepare"] progress').value).toBeCloseTo(.25)
  expect(host.querySelector('[data-stage="finish"] progress').value).toBe(0)
  expect(host.textContent).not.toMatch(/EM field ready|Preparing frame|Completion estimate/)
  expect(host.querySelector('[data-stop]')).toBeTruthy()
  const queued=document.createElement('div');queued.innerHTML=videoJobCard(backend({status:'queued'}))
  expect(queued.querySelector('[data-stage="trajectory"] progress').hasAttribute('value')).toBe(false)   // indeterminate
 })
 it('keeps one short remaining-time line',()=>{
  const now=1e12
  expect(stageEta(backend({status:'rendering',completed_frames:30,measured_frame_seconds:10}),now)).toBe('~10 min left')
  expect(stageEta(backend({progress:{partial:{frameFraction:.25,framesStartedAt:now/1000-60}}}),now)).toBe('~3 min left to prepare')
  expect(stageEta(backend({status:'failed'}),now)).toBe('')
 })
})
