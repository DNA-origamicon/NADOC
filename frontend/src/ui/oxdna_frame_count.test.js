// @vitest-environment jsdom
import {it,expect,vi} from 'vitest'
import {sampledFrameCount,initOxdnaFrameCount} from './oxdna_frame_count.js'
it('counts per stage including metadata seed frames, rather than rounding the whole chain',()=>{
 expect(sampledFrameCount({n_frames:8,stages:[{n_frames:4},{n_frames:4}]},3)).toBe(4)
 expect(sampledFrameCount({n_frames:2301,stages:[{n_frames:101},{n_frames:100},{n_frames:100},{n_frames:2000}]},10)).toBe(231)
 for(const n of [0,NaN,1.5,100000001])expect(sampledFrameCount({},n)).toBeNull()
})
it('fetches only metadata when selected, updates on typing, and rejects stale job/scope replies',async()=>{
 document.body.innerHTML='<span id="count"></span><input id="interval" type="number" value="1"><input id="chain" type="checkbox">'
 const output=document.querySelector('#count'),interval=document.querySelector('#interval'),chain=document.querySelector('#chain')
 let selected=false,job='a';const requests=[]
 const getMetadata=vi.fn((id,scope,signal)=>new Promise(resolve=>requests.push({id,scope,signal,resolve})))
 const count=initOxdnaFrameCount({output,interval,chain,selected:()=>selected,getJobId:()=>job,getMetadata})
 count.sync();expect(getMetadata).not.toHaveBeenCalled()
 selected=true;count.sync();await Promise.resolve();requests[0].resolve({n_frames:2000,stages:[{n_frames:2000}]});await vi.waitFor(()=>expect(output.textContent).toBe('2,000 available · 2,000 to load'))
 interval.value='10';interval.dispatchEvent(new Event('input'));expect(output.textContent).toBe('2,000 available · 200 to load');expect(getMetadata).toHaveBeenCalledTimes(1)
 interval.value='';interval.dispatchEvent(new Event('input'));expect(output.textContent).toContain('enter a valid interval')
 chain.checked=true;count.sync();await Promise.resolve();expect(requests[1].scope).toBe('lineage')
 job='b';count.sync();await Promise.resolve();expect(requests[1].signal.aborted).toBe(true)
 requests[1].resolve({n_frames:999});requests[2].resolve({n_frames:30});interval.value='2';await vi.waitFor(()=>expect(output.textContent).toBe('30 available · 15 to load'))
 selected=false;count.sync();expect(output.hidden).toBe(true)
})
