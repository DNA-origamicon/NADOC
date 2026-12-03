import { it, expect, vi, afterEach } from 'vitest'
import { getOxdnaFramesSurface, getMdFramesSurface } from './client.js'
vi.mock('./surface_progress_request.js', async original => ({ ...(await original()), withSurfaceProgress: (path, headers, fn) => fn(headers) }))
afterEach(()=>vi.unstubAllGlobals())
it('uses binary batches for both engines with unchanged frame selection and quality',async()=>{
  const empty=new ArrayBuffer(8);new DataView(empty).setUint32(0,0x4E534231,true)
  const fetcher=vi.fn(async()=>({ok:true,headers:new Headers(),arrayBuffer:async()=>empty}))
  vi.stubGlobal('fetch',fetcher)
  expect(await getOxdnaFramesSurface('job',[3,9],{detail:'chimerax',stride:4},false,'full')).toEqual({})
  expect(await getMdFramesSurface('job',[3,9],{detail:'chimerax',stride:4})).toEqual({})
  expect(fetcher.mock.calls[0][0]).toContain('/frames-surface?binary=true&align=false&scope=full')
  expect(fetcher.mock.calls[1][0]).toContain('/md/jobs/job/frames-surface?binary=true')
  for(const [,options] of fetcher.mock.calls)expect(JSON.parse(options.body)).toMatchObject({frame_indices:[3,9],detail:'chimerax',stride:4})
})
it('preserves the server memory-budget error',async()=>{
  vi.stubGlobal('fetch',vi.fn(async()=>({ok:false,status:413,json:async()=>({detail:'Choose fewer frames'})})))
  await expect(getOxdnaFramesSurface('job',[0])).rejects.toThrow('Choose fewer frames')
})
