// @vitest-environment jsdom
import {it, expect, vi} from 'vitest'
import {oxdnaVramRows,oxdnaVramText,initOxdnaVramPreview} from './oxdna_vram.js'
const forecast={available:true,estimated_peak_mib:782.5,planning_mib:1152,scope:'upstream-reference'}
it('distinguishes estimated peak, planning allowance, unavailable and CPU-only',()=>{
 expect(oxdnaVramRows(forecast)).toContainEqual(['Estimated VRAM','0.76 GiB (upstream CUDA reference)'])
 expect(oxdnaVramText(forecast)).toContain('1.13 GiB')
 expect(oxdnaVramText({available:false,reason:'Different build'})).toContain('Different build')
 expect(oxdnaVramText({available:true,scope:'cpu'})).toContain('CPU-only')
 expect(oxdnaVramText({...forecast,within_particle_range:false})).toContain('Extrapolated')
 expect(oxdnaVramText({...forecast,conditions_measured:false})).toContain('temperature/salt')
})
it('renders the real response and suppresses stale job responses',async()=>{
 const mount=document.createElement('div');document.body.append(mount)
 let resolve
 const fetchPreview=vi.fn().mockImplementationOnce(()=>new Promise(r=>resolve=r)).mockResolvedValue(forecast)
 const view=initOxdnaVramPreview({mount,fetchPreview,getShape:()=>({oxdna_job_id:'job'})})
 const pending=view.refresh();await view.refresh();resolve({available:false,reason:'old job'});await pending
 expect(mount.textContent).toContain('0.76 GiB');expect(mount.textContent).not.toContain('old job')
 expect(fetchPreview).toHaveBeenCalledWith({oxdna_job_id:'job'})
 view.dispose();mount.remove()
})
