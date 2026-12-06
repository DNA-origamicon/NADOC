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
