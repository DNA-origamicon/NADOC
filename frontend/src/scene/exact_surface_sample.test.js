import {it,expect,vi} from 'vitest'
import {exactSurfaceSample} from './exact_surface_sample.js'
it('preserves source-frame mapping and refuses a stale response',async()=>{
  const mesh={vertices:[1,2,3],faces:[]}, apply=vi.fn()
  const api={getOxdnaFramesSurface:vi.fn(async()=>({'25':mesh}))}
  const options={api,jobId:'md',from:0,to:1,t:.5,neighbors:{before:null,after:2},
    source:i=>i==null?null:i+25,params:{detail:'chimerax',stride:100},align:true,scope:'lineage',live:()=>true,apply}
  expect(await exactSurfaceSample(options)).toBe(true)
  expect(api.getOxdnaFramesSurface).toHaveBeenCalledWith('md',[25],{detail:'chimerax',stride:100,
    sample:{to:26,t:.5,before:null,after:27}},true,'lineage')
  expect(apply).toHaveBeenCalledWith(mesh)
  apply.mockClear()
  expect(await exactSurfaceSample({...options,live:()=>false})).toBe(false)
  expect(apply).not.toHaveBeenCalled()
})
