// @vitest-environment jsdom
import { it, expect, vi } from 'vitest'
import { frameOptions, helicesInFrame, framePlane, sliceLatticeDesign, createLatticeFramePicker } from './lattice_frame_picker.js'
const design = { lattice_frames: [{ id:'a',plane:'XY',placement_cluster_id:'ca' },{ id:'b',plane:'XZ',placement_cluster_id:'cb' }],
  cluster_transforms:[{id:'ca',name:'First'},{id:'cb',name:'Second'}],
  helices:[{id:'h1',grid_pos:[0,0],lattice_frame_id:'a'},{id:'h2',grid_pos:[0,0],lattice_frame_id:'b'}] }
it('keeps same-cell helices distinct and names their planes', () => {
  expect(helicesInFrame(design,'a').map(h=>h.id)).toEqual(['h1'])
  expect(helicesInFrame(design,'b').map(h=>h.id)).toEqual(['h2'])
  expect(framePlane(design,'b')).toBe('XZ')
  expect(frameOptions(design).map(f=>f.label)).toEqual(['1: First · XY','2: Second · XZ'])
  expect(frameOptions({helices:[{id:'old'}]})).toEqual([{id:'',label:'Original lattice'}])
})
it('preserves selection on refresh and recovers when a frame disappears', () => {
  const host=document.createElement('div'), changed=vi.fn()
  const picker=createLatticeFramePicker(host,changed)
  picker.update(design)
  const select=host.querySelector('select')
  expect(picker.frameId()).toBe('a')
  select.value='b';select.dispatchEvent(new Event('change'))
  expect(changed).toHaveBeenCalledOnce()
  picker.update(design);expect(picker.frameId()).toBe('b')
  picker.update({...design,lattice_frames:design.lattice_frames.slice(0,1)})
  expect(picker.frameId()).toBe('a')
})

it('keeps unframed extrusions with their placement cluster in the slice only', () => {
  const part = {
    ...design,
    cluster_transforms: [{ id: 'ca', helix_ids: ['h1', 'h_XY_3_1', 'h_XY_3_3'] }],
    helices: [...design.helices, { id: 'h_XY_3_1', grid_pos: [3, 1] }, { id: 'h_XY_3_3', grid_pos: [3, 3] }],
  }
  const slice = sliceLatticeDesign(part)
  expect(frameOptions(slice).map(f => f.id)).toEqual(['a', 'b'])
  expect(helicesInFrame(slice, 'a').map(h => h.id)).toEqual(['h1', 'h_XY_3_1', 'h_XY_3_3'])
  expect(helicesInFrame(part, null)).toHaveLength(2)
})

it('leaves conflicting, ambiguous, unrelated and wrong-plane cells on their original lattice', () => {
  const part = {
    ...design,
    cluster_transforms: [{ id: 'ca', helix_ids: ['collision', 'ambiguous', 'h_XZ_1_1'] },
      { id: 'cb', helix_ids: ['ambiguous'] }],
    helices: [...design.helices, { id: 'collision', grid_pos: [0, 0] },
      { id: 'ambiguous', grid_pos: [1, 0] }, { id: 'h_XZ_1_1', grid_pos: [1, 1] },
      { id: 'unrelated', grid_pos: [1, 2] }],
  }
  expect(sliceLatticeDesign(part)).toEqual(part)
})
