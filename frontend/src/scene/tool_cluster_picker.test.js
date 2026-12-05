import { expect, it, vi } from 'vitest'
import { createToolClusterPicker } from './tool_cluster_picker.js'
it('shares exact-first/nearest resolution and highlights the entire allowed cluster',()=>{
  const a={nuc:{helix_id:'a'}}, b={nuc:{helix_id:'b'}}, c={nuc:{helix_id:'c'}}
  const show=vi.fn(),clear=vi.fn(),exact=vi.fn(()=>a)
  const nearest=vi.fn((x,y,eligible)=>[a,c].find(eligible))
  const picker=createToolClusterPicker({getDesign:()=>({cluster_transforms:[{id:'A',helix_ids:['a','b']},{id:'B',helix_ids:['c']}]}),
    exact,nearest,entries:()=>[a,b,c],position:()=>[0,0,0],show,clear})
  expect(picker.pick(10,20,['A','B'])).toBe('A')
  expect(nearest).not.toHaveBeenCalled()
  expect(show.mock.lastCall[0].map(e=>e.nuc.helix_id)).toEqual(['a','b'])
  expect(picker.pick(10,20,['B'])).toBe('B')
  expect(show.mock.lastCall[0].map(e=>e.nuc.helix_id)).toEqual(['c'])
  exact.mockReturnValue(null)
  expect(picker.pick(30,40,['A'])).toBe('A')
  expect(nearest).toHaveBeenLastCalledWith(30,40,expect.any(Function))
  expect(picker.pick(30,40,[])).toBeNull()
  expect(clear).toHaveBeenCalled()
  picker.clear()
  expect(clear).toHaveBeenCalledTimes(2)
})
