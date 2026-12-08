// @vitest-environment jsdom
import {expect,it,vi} from 'vitest'
import {createEMMapJob} from './em_map_job.js'

it('polls actual progress and retains the complete map until cleared',async()=>{
 const api={_request:vi.fn().mockResolvedValueOnce({id:'one'}).mockResolvedValueOnce({status:'complete',progress:{stage:'Sampled 100 points',completed:2,total:2},result:{tile_count:2}}).mockResolvedValue({ok:true})}
 const progress=vi.fn(),job=createEMMapJob(api,progress)
 expect(await job.solve({particles:[]})).toEqual({tile_count:2,map_id:'one'})
 expect(progress).toHaveBeenCalledWith({stage:'Sampled 100 points',completed:2,total:2})
 await job.tile(1,true,new AbortController().signal)
 expect(api._request.mock.lastCall[1]).toBe('/em-analysis/maps/one/tiles/1?smooth=true')
 await job.tile(1,true,new AbortController().signal,3)
 expect(api._request.mock.lastCall[1]).toBe('/em-analysis/maps/one/tiles/1?smooth=true&minimum=3')
 await job.dispose()
 expect(api._request.mock.lastCall.slice(0,2)).toEqual(['DELETE','/em-analysis/maps/one'])
})
it('retires a worker created after cancellation',async()=>{
 let created
 const api={_request:vi.fn().mockImplementationOnce(()=>new Promise(r=>{created=r})).mockResolvedValue({cancelled:true})}
 const job=createEMMapJob(api),pending=job.solve({})
 const retired=job.dispose();created({id:'late'});await retired
 await expect(pending).rejects.toThrow('Cancelled')
 expect(api._request.mock.lastCall.slice(0,2)).toEqual(['DELETE','/em-analysis/maps/late'])
})
it('surfaces worker failures without accepting partial tiles',async()=>{
 const api={_request:vi.fn().mockResolvedValueOnce({id:'bad'}).mockResolvedValueOnce({status:'failed',error:'No convergence'})}
 const job=createEMMapJob(api)
 await expect(job.solve({})).rejects.toThrow('No convergence')
 await job.dispose()
})
it('waits for worker deletion before allowing cleanup to finish',async()=>{
 let deleted,finished=false
 const api={_request:vi.fn().mockResolvedValueOnce({id:'one'}).mockResolvedValueOnce({status:'complete',result:{tile_count:1}})
   .mockImplementationOnce(()=>new Promise(r=>{deleted=r}))}
 const job=createEMMapJob(api);await job.solve({})
 const retiring=job.dispose().then(()=>{finished=true})
 await vi.waitFor(()=>expect(deleted).toBeTypeOf('function'))
 expect(finished).toBe(false)
 deleted({cancelled:true});await retiring;expect(finished).toBe(true)
})
