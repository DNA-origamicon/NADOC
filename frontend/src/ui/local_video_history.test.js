// @vitest-environment jsdom
import {it,expect,vi} from 'vitest'
import {withVideoHistory} from './local_video_history.js'
it('streams seekable chunks and finalizes measured history without a file picker',async()=>{
 const calls=[],fetchImpl=vi.fn(async(path,opts)=>{calls.push([path,opts]);return {ok:true,json:async()=>path.endsWith('/local')?{id:'abc'}:{}}})
 const args={animation:{name:'Camera',fps:5,keyframes:[{hold_duration_s:1}]},photoRenderer:{getSettings:()=>({pathTracing:true,pathTraceExportBackend:'optix'})},width:64,height:64,options:{format:'mp4'},signal:new AbortController().signal}
 await withVideoHistory(args,async opts=>{
  const writer=opts.videoDestination.getWriter();await writer.write({position:0,data:new Uint8Array([1,2])});await writer.write({position:1,data:new Uint8Array([3])});await writer.close()
  opts.onFrameTiming(0,2000)
 },{getSpec:async()=>({document:{name:'Design'}}),fetchImpl})
 expect(calls.map(c=>c[0])).toContain('/api/video-jobs/abc/chunk?offset=1')
 expect(JSON.parse(calls.at(-1)[1].body).frame_timings).toEqual({'0':2})
})
it('does not register or render after cancellation',async()=>{
 const c=new AbortController();c.abort();const fetchImpl=vi.fn(),render=vi.fn()
 await expect(withVideoHistory({signal:c.signal},render,{getSpec:vi.fn(),fetchImpl})).rejects.toMatchObject({name:'AbortError'})
 expect(fetchImpl).not.toHaveBeenCalled();expect(render).not.toHaveBeenCalled()
})
