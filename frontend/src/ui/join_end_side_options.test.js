import { expect, it, vi } from 'vitest'
import { createEndSideOptions } from './join_end_side_options.js'
it('renders accessible selection and square-lattice pose controls', () => {
  const onPick = vi.fn(), onStage = vi.fn(), onParameters = vi.fn()
  const options = createEndSideOptions({onPick,onStage,onParameters})
  const host = {cluster_id:'a',name:'Crossbar',eligible:true,min_bp:4,max_bp:95,midpoint_bp:49,faces:[{id:'row-',kind:'side'}]}
  options.render({method:'end_to_side',faceStage:'side-face',faceCatalog:[host],first:{cluster_id:'a'},params:{attachment_bp:49,quarter_turns:0}})
  const select = options.root.querySelector('select'); select.value = 'row-'; select.dispatchEvent(new Event('change'))
  expect(onPick).toHaveBeenCalledWith('a','row-')
  options.root.querySelector('[data-center]').click(); expect(onParameters).toHaveBeenCalledWith({attachment_bp:49})
  expect(options.root.querySelector('[data-turn="1"]').disabled).toBe(true)
  options.render({method:'end_to_side',faceStage:'review',faceCatalog:[host],first:{cluster_id:'a',face_id:'row-'},second:{cluster_id:'b',face_id:'end'},params:{attachment_bp:49,quarter_turns:2}})
  expect(options.root.querySelector('[data-turn="2"]').getAttribute('aria-pressed')).toBe('true')
  options.root.querySelector('[data-turn="3"]').click(); expect(onParameters).toHaveBeenCalledWith({quarter_turns:3,rotation_deg:null})
  const angle=options.root.querySelector('#join-intersection-angle')
  expect(angle.disabled).toBe(false)
  angle.value='60';angle.dispatchEvent(new Event('change'))
  expect(onParameters).toHaveBeenCalledWith({intersection_angle_deg:60})
  options.root.querySelector('[data-stage="side-cluster"]').click(); expect(onStage).toHaveBeenCalledWith('side-cluster')
})

it('offers all twelve honeycomb rotations and names the selected native face',()=>{
  const onParameters=vi.fn(), options=createEndSideOptions({onPick:vi.fn(),onStage:vi.fn(),onParameters})
  const host={cluster_id:'h',name:'Crossbar',eligible:true,lattice_type:'HONEYCOMB',depth_step:.5,
    faces:[{id:'hc-1',kind:'side',label:'Side 2 · 30°'}]}
  options.render({method:'end_to_side',faceStage:'review',faceCatalog:[host],first:{cluster_id:'h',face_id:'hc-1'},
    second:{cluster_id:'s',face_id:'end'},params:{attachment_bp:48,quarter_turns:0,rotation_deg:30,corner_depth:.5}})
  const select=options.root.querySelector('#join-rotation-deg')
  expect(select.hidden).toBe(false); expect(select.options).toHaveLength(12)
  expect(select.value).toBe('30')
  expect(options.root.querySelector('.join-quarter-turns').hidden).toBe(true)
  expect(options.root.querySelector('[data-side-face]').textContent).toBe('Side 2 · 30°')
  select.value='210';select.dispatchEvent(new Event('change'))
  expect(onParameters).toHaveBeenCalledWith({rotation_deg:210,quarter_turns:0})
})

it('uses discrete ordinary angles and continuous phase-aware angles', () => {
  const onParameters = vi.fn()
  const options = createEndSideOptions({onParameters})
  const state = {method:'end_to_side', faceStage:'review', faceCatalog:[], second:{face_id:'end'}}
  options.render({...state, params:{intersection_angle_deg:90}})
  const slider = options.root.querySelector('#join-angle-slider')
  const number = options.root.querySelector('#join-intersection-angle')
  expect([slider.min,slider.max,slider.step]).toEqual(['60','120','15'])
  slider.value = '147'
  slider.dispatchEvent(new Event('input'))
  expect(number.value).toBe('120')
  expect(onParameters).toHaveBeenLastCalledWith({intersection_angle_deg:120})
  number.value='75'
  number.dispatchEvent(new Event('input'))
  expect(slider.value).toBe('75')
  number.value='74'
  number.dispatchEvent(new Event('input'))
  expect(number.getAttribute('aria-invalid')).toBe('true')
  options.render({...state, params:{phaseAware:true, intersection_angle_deg:90}})
  expect(slider.disabled || number.disabled).toBe(false)
  expect([slider.min,slider.max,slider.step]).toEqual(['5','175','0.1'])
  expect(number.step).toBe('any')
  number.value='104.73'
  number.dispatchEvent(new Event('input'))
  expect(onParameters).toHaveBeenLastCalledWith({intersection_angle_deg:104.73})
  expect(number.getAttribute('aria-invalid')).toBe('false')
  slider.value='105.4'
  slider.dispatchEvent(new Event('input'))
  expect(onParameters).toHaveBeenLastCalledWith({intersection_angle_deg:105.4}, 'drag')
  slider.dispatchEvent(new Event('change'))
  expect(onParameters).toHaveBeenLastCalledWith({intersection_angle_deg:105.4}, 'release')
  expect(number.value).toBe('105.4')
  expect(options.root.querySelector('#join-angle-limit').textContent).toContain('Continuous')
})

it('narrows the red-zone limits for a short stem and follows the selected roll', async () => {
  const {phaseAngleRange} = await import('./join_angle.js')
  const stem = {cluster_id:'stem',min_bp:0,max_bp:80,display_frame:{
    axis:[0,0,1],row:[0,1,0],axes:[{start:[0,0,0]},{start:[6.75,15.75,0]}]}}
  const limits = (turns,autoRoll=false) => phaseAngleRange([stem], {cluster_id:'stem'},
    {corner_depth:2,quarter_turns:turns,autoRoll})
  const [lo,hi] = limits(0)
  expect(lo).toBeGreaterThan(5)
  expect(hi).toBeLessThan(175)
  expect(lo+hi).toBeCloseTo(180)
  expect(hi).toBeGreaterThan(140)
  expect(limits(1)[1]).toBeGreaterThan(hi)
  expect(limits(0,true)).toEqual(limits(1))
  stem.max_bp=500
  expect(limits(0)[1]).toBeGreaterThan(hi)
})

it('bounds both crossbar arms and shifts the usable slider sector when the pivot moves', () => {
  const options = createEndSideOptions({onParameters:vi.fn()})
  const host = {cluster_id:'h',min_bp:0,max_bp:128}
  const stem = {cluster_id:'s',min_bp:0,max_bp:688,display_frame:{
    axis:[0,0,1],row:[0,1,0],axes:[{start:[0,0,0]},{start:[15.75,15.75,0]}]}}
  const slider = options.root.querySelector('#join-angle-slider')
  function render(bp) {
    options.render({method:'end_to_side',faceStage:'review',faceCatalog:[host,stem],
      first:{cluster_id:'h', face_id:'row+'},second:{cluster_id:'s', face_id:'start'},
      params:{phaseAware:true,attachment_bp:bp,corner_depth:1,quarter_turns:0,intersection_angle_deg:90}})
    return [Number(slider.min),Number(slider.max),parseFloat(slider.parentElement.style.getPropertyValue('--valid-offset'))]
  }
  const [lo,hi,offset] = render(28)
  expect(lo).toBeGreaterThan(60)
  expect(hi).toBeGreaterThan(120)
  expect(offset).toBeGreaterThan(0)
  const [left,right,reverse] = render(100)
  expect(left).toBeCloseTo(180-hi)
  expect(right).toBeCloseTo(180-lo)
  expect(reverse).toBeCloseTo(-offset)
  expect(render(64)[2]).toBeCloseTo(0)
  host.max_bp = 704
  expect(render(352).slice(0,2)).toEqual([5,175])
})

it('keeps the selected stem end and legal residual return sites in the angular bound', async () => {
  const {phaseAngleRange} = await import('./join_angle.js')
  const axes = Array.from({length:8},(_,i)=>({helix_id:String(i), start:[0,i*2.25,0]}))
  const stem = {cluster_id:'s',min_bp:0,max_bp:80,display_frame:{axis:[0,0,1],row:[0,1,0],axes}}
  const range = end => phaseAngleRange([stem],{cluster_id:'s',face_id:end},{corner_depth:1,quarter_turns:0})
  const base = range('end')
  axes[6].last_returns={start:{'5':48,'7':76},end:{'5':76}}
  expect(range('start')[0]).toBeGreaterThan(base[0])
  expect(range('end')).toEqual(base)
})

it('distinguishes the honeycomb phase-aware roll controls from ordinary End to side',()=>{
  const onParameters=vi.fn(), options=createEndSideOptions({onPick:vi.fn(),onStage:vi.fn(),onParameters})
  const host={cluster_id:'h',lattice_type:'HONEYCOMB',depth_step:.5,faces:[]}
  options.render({method:'end_to_side',faceStage:'review',faceCatalog:[host],first:{cluster_id:'h',face_id:'hc-6'},
    second:{cluster_id:'s',face_id:'end'},params:{phaseAware:true,autoRoll:true,attachment_bp:48,corner_depth:.5,intersection_angle_deg:90}})
  expect(options.root.querySelector('#join-rotation-deg').hidden).toBe(true)
  expect(options.root.querySelector('.join-quarter-turns').hidden).toBe(false)
  expect(options.root.querySelector('[data-rotation-help]').textContent).toContain('same polarity')
  options.root.querySelector('[data-turn="2"]').click()
  expect(onParameters).toHaveBeenCalledWith({quarter_turns:2,rotation_deg:null,autoRoll:false})
})
