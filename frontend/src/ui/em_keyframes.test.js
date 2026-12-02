// @vitest-environment jsdom
import {it,expect,vi,afterEach} from 'vitest'
import {initEMKeyframes} from './em_keyframes.js'
import {settleEMExport} from '../scene/em_export.js'
let runtime
const frame=x=>new Float32Array([x,2,3,1,0,0,0,0,1])
function setup(){
 let pose=[1,2,3]
 const data={key:'range',keys:[['__gold__',0]],frames:[frame(1),frame(4)],frameStart:10,frameStep:2,currentIndex:10,transition:null}
 const ctrl={emTrajectory:()=>data,activeJobId:()=> 'job',setEMPlaybackPreparation:vi.fn()},scene={}
 const overlay={show:vi.fn(),showTransition:vi.fn(),clear:vi.fn(),dispose:vi.fn()}
 const api={_request:vi.fn(async(method,path)=>method==='DELETE'?{}:path==='/em-analysis/trajectories'?{id:'batch'}:path.includes('/frames/')?{peak_intensity:2}:{frames:[10,12],status:'complete',completed:2,total:2})}
 runtime=initEMKeyframes({scene,api,displays:{oxdna:()=>ctrl},captureSimulation:()=>[{id:'gold',diameter_nm:20,center_nm:pose}],overlayFactory:()=>overlay,pollMs:0})
 return {ctrl,data,api,overlay,scene,pose:x=>{pose=x},options:{start:0,end:1,keyframeId:'k',settings:{wavelength:520,mode:'volume'}}}
}
afterEach(()=>{runtime?.dispose();runtime=null})
it('prepares selected source frames once, waits for fields, and feeds export and smooth endpoints',async()=>{
 const {ctrl,data,api,overlay,scene,pose,options}=setup()
 const status=document.createElement('small');status.dataset.trajectoryEmStatus='k';status._setPreviewProgress=vi.fn();document.body.append(status)
 expect(await runtime.settle(ctrl,options)).toBe(true)
 const payload=api._request.mock.calls.find(c=>c[0]==='POST')[2]
 expect(payload.frames.map(f=>f.frame_index)).toEqual([10,12]);expect(payload.frames[0].input.wavelength_nm).toBe(520)
 expect(overlay.show).toHaveBeenCalledTimes(1)
 expect(status._setPreviewProgress).toHaveBeenLastCalledWith({active:false,complete:true,done:2,total:2})
 const playback=ctrl.setEMPlaybackPreparation.mock.calls.at(-1)[0]
 expect(await playback([10,12])).toBe(true)
 data.transition={from:10,to:12,t:.5,frame:frame(2.5)};pose([2.5,2,3])
 await runtime.settle(ctrl,options);await settleEMExport(scene)
 expect(overlay.showTransition).toHaveBeenCalledWith(expect.anything(),expect.anything(),.5,expect.anything())
 expect(api._request.mock.calls.filter(c=>c[0]==='POST')).toHaveLength(1)
 runtime.suspend(ctrl);expect(overlay.clear).toHaveBeenCalled();expect(ctrl.setEMPlaybackPreparation).toHaveBeenLastCalledWith(null)
})
it('prepares a reversed keyframe interval in source order while playback remains reversible',async()=>{
 const {ctrl,api,options}=setup();options.start=1;options.end=0
 expect(await runtime.settle(ctrl,options)).toBe(true)
 const payload=api._request.mock.calls.find(c=>c[0]==='POST')[2]
 expect(payload.frames.map(f=>f.frame_index)).toEqual([10,12])
})
it('finishes the selected batch and warms the first interpolation pair before playback starts',async()=>{
 const {ctrl,api,options}=setup()
 expect(await runtime.prepare(ctrl,options)).toBe(true)
 expect(api._request.mock.calls.filter(c=>c[0]==='POST')).toHaveLength(1)
 expect(api._request).toHaveBeenCalledWith('GET','/em-analysis/trajectories/batch/frames/0',undefined,expect.anything())
 expect(api._request).toHaveBeenCalledWith('GET','/em-analysis/trajectories/batch/frames/1',undefined,expect.anything())
 expect(ctrl.setEMPlaybackPreparation).toHaveBeenCalledWith(expect.any(Function))
})
it('blocks export with a mismatched nanoparticle pose instead of silently dropping EM',async()=>{
 const {ctrl,options,pose}=setup();await runtime.settle(ctrl,options);pose([20,2,3])
 await expect(runtime.settle(ctrl,options)).rejects.toThrow('does not match')
})
it('cancels a late submission and never displays it after leaving the keyframe',async()=>{
 const {ctrl,api,overlay,options}=setup();let finish
 api._request.mockImplementation(async(method,path)=>method==='POST'?await new Promise(r=>{finish=r}):{})
 const work=runtime.settle(ctrl,options)
 await vi.waitFor(()=>expect(finish).toBeTypeOf('function'))
 runtime.suspend(ctrl);finish({id:'late'})
 expect(await work).toBe(false);expect(overlay.show).not.toHaveBeenCalled()
 expect(api._request).toHaveBeenCalledWith('DELETE','/em-analysis/trajectories/late',undefined,expect.anything())
})
it('reports failed field preparation rather than rendering a frame without EM',async()=>{
 const {ctrl,api,options}=setup()
 api._request.mockImplementation(async(method,path)=>path==='/em-analysis/trajectories'?{id:'batch'}:{frames:[],status:'failed',error:'solver failed'})
 await expect(runtime.settle(ctrl,options)).rejects.toThrow('solver failed')
})
it('recolors the displayed trajectory field when the legend colormap changes',async()=>{
 const {ctrl,overlay,options}=setup()
 localStorage.setItem('nadoc.em.colors.v1',JSON.stringify({colormap:'magma',colorMinimum:1,maximum:50}))
 expect(await runtime.settle(ctrl,options)).toBe(true)
 expect(overlay.show).toHaveBeenCalledTimes(1)
 const {saveEMColors}=await import('./em_color_settings.js')
 saveEMColors({colormap:'viridis',colorMinimum:2,maximum:80})
 expect(overlay.show).toHaveBeenCalledTimes(2)
 expect(overlay.show.mock.calls[1][1]).toMatchObject({colormap:'viridis',colorMinimum:2,maximum:80})
 runtime.suspend(ctrl);saveEMColors({colormap:'magma',colorMinimum:1,maximum:50})
 expect(overlay.show).toHaveBeenCalledTimes(2)            // nothing shown after leaving the keyframe
 localStorage.removeItem('nadoc.em.colors.v1')
})
