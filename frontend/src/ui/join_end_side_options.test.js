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
  options.root.querySelector('[data-turn="3"]').click(); expect(onParameters).toHaveBeenCalledWith({quarter_turns:3})
  const angle=options.root.querySelector('#join-intersection-angle')
  expect(angle.disabled).toBe(false)
  angle.value='60';angle.dispatchEvent(new Event('change'))
  expect(onParameters).toHaveBeenCalledWith({intersection_angle_deg:60})
  options.root.querySelector('[data-stage="side-cluster"]').click(); expect(onStage).toHaveBeenCalledWith('side-cluster')
})
