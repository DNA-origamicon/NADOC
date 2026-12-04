// @vitest-environment jsdom
import {it,expect,vi,afterEach} from 'vitest'
import {dedicatedEligibility,frameRange,initDedicatedRange,renderDedicatedVideo} from './dedicated_local_video.js'
vi.mock('../scene/photo_renderer/dedicated_capture.js',()=>({createDedicatedCapture:write=>write}))
afterEach(()=>{document.body.innerHTML='';vi.restoreAllMocks()})
function args(){return {animation:{name:'Move',fps:30,keyframes:[{hold_duration_s:1,transition_duration_s:1}]},
 options:{format:'mp4'},width:1280,height:720,photoRenderer:{getSettings:()=>({pathTracing:true,pathTraceExportBackend:'optix'})}}}
it('routes supported native movies and preserves unsupported browser effects',()=>{
 const a=args();expect(dedicatedEligibility(a)).toBe('')
 a.options.format='gif';expect(dedicatedEligibility(a)).toMatch(/browser/)
 a.options.format='webm';a.animation.keyframes[0].text='Title';expect(dedicatedEligibility(a)).toMatch(/text/)
 a.animation.keyframes[0].text='';a.localContext={document:{annotations:[{}]}};expect(dedicatedEligibility(a)).toMatch(/Annotations/)
 a.localContext={scene:{traverseVisible:f=>f({isPoints:true,userData:{emSamples:true}})}};expect(dedicatedEligibility(a)).toMatch(/points/)
})
it('ranges respect the full capture grid and reject fractional or out-of-bounds frames',()=>{
 const a=args().animation;expect(frameRange(a,30,45,3)).toEqual({start:45,count:3})
 expect(frameRange(a,30)).toEqual({start:0,count:60})
 expect(()=>frameRange(a,30,59,2)).toThrow(/range/)
 expect(()=>frameRange(a,30,1.5,1)).toThrow(/range/)
})
it('range controls use optional count and clean up on dispose',()=>{
 const button=document.createElement('button');document.body.append(button)
 const ui=initDedicatedRange(button);expect(ui.read()).toEqual({start:0,count:null})
 document.querySelector('[data-native-start]').value='45';document.querySelector('[data-native-count]').value='3'
 expect(ui.read()).toEqual({start:45,count:3});ui.dispose();expect(document.querySelector('details')).toBeNull()
})
function setup(){
 const a=args(),calls=[],seeks=[];let options
 a.player={play:vi.fn(),pause:vi.fn(),stop:vi.fn(),seekTo:t=>seeks.push(t),settleFrame:vi.fn(async()=>true),setLockFov:vi.fn()}
 const session={dispose:vi.fn(),renderFrameToCanvas:async()=>{
  await options.packageRequest({width:4,height:4})
  await options.captureTile({depth:new Uint8Array(4),cells:[],shaders:{},tileView:{},settings:{}})
 }}
 a.photoRenderer.beginFrameSession=vi.fn((w,h,o)=>{options=o;return session})
 const fetchImpl=vi.fn(async(path,o)=>{calls.push([path,o]);return {ok:true,json:async()=>path.endsWith('/dedicated')?{id:'job'}:path.includes('/asset/')?{name:'assets/'+calls.length,sha256:'checksum'}:{status:'completed',completed_frames:2}}})
 return {a,calls,seeks,session,fetchImpl}
}
it('prepares selected frames, submits before polling and always restores the player',async()=>{
 const s=setup(),onJob=vi.fn();await renderDedicatedVideo(s.a,{fetchImpl:s.fetchImpl,onJob,range:{start:45,count:2}})
 expect(onJob).toHaveBeenCalledWith({id:'job'})
 expect(s.seeks).toEqual([1.5,46/30]);expect(s.session.dispose).toHaveBeenCalledOnce();expect(s.a.player.stop).toHaveBeenCalledOnce()
 expect(s.a.player.settleFrame).toHaveBeenCalledWith({exact:true})
 const manifest=JSON.parse(s.calls.find(([p])=>p.endsWith('/start'))[1].body)
 expect(manifest.frames.map(f=>f.index)).toEqual([45,46]);expect(manifest.frames[0].tiles).toHaveLength(1)
 expect(manifest.format).toBe('nadoc-dedicated-video-v2')
 expect(Object.keys(manifest.encodings).sort()).toEqual(Object.keys(manifest.assets).sort())
 expect(manifest.package_stats.reused).toBeGreaterThan(0)   // shared shaders/depth across frames
 expect(s.calls.at(-1)[0]).toBe('/api/video-jobs/job')
})
it('cancels incomplete packages and restores state when scene capture fails',async()=>{
 const s=setup();s.session.renderFrameToCanvas=async()=>{throw new Error('capture failed')}
 await expect(renderDedicatedVideo(s.a,{fetchImpl:s.fetchImpl,range:{start:0,count:1}})).rejects.toThrow('capture failed')
 expect(s.calls.some(([p])=>p.endsWith('/cancel'))).toBe(true)
 expect(s.calls.some(([p])=>p.endsWith('/start'))).toBe(false)
 expect(s.a.player.stop).toHaveBeenCalledOnce();expect(s.session.dispose).toHaveBeenCalledOnce()
})
it('waits for the creation receipt so cancellation cannot orphan an untracked job',async()=>{
 const s=setup(),controller=new AbortController();s.a.signal=controller.signal
 const original=s.fetchImpl
 s.fetchImpl=async(path,options)=>{const response=await original(path,options);if(path.endsWith('/dedicated'))controller.abort();return response}
 await expect(renderDedicatedVideo(s.a,{fetchImpl:s.fetchImpl,range:{start:0,count:1}})).rejects.toMatchObject({name:'AbortError'})
 expect(s.calls.find(([p])=>p.endsWith('/dedicated'))[1].signal).toBeUndefined()
 expect(s.calls.at(-1)[0]).toMatch(/\/cancel$/)
 expect(s.a.player.play).not.toHaveBeenCalled()
})
it('streams frame zero before preparing frame one and seals after the final frame',async()=>{
 const s=setup(),events=[]
 const original=s.fetchImpl
 s.a.player.seekTo=t=>events.push(`seek:${t}`)
 s.fetchImpl=async(path,options)=>{if(path.includes('/frame/')||path.endsWith('/seal'))events.push(path.split('/').slice(-2).join('/'));return original(path,options)}
 await renderDedicatedVideo(s.a,{fetchImpl:s.fetchImpl,range:{start:0,count:2},streaming:true})
 expect(events).toEqual(['seek:0','frame/0',`seek:${1/30}`,'frame/1','job/seal'])
 expect(s.calls.some(([p])=>p.endsWith('/start'))).toBe(false)
})
it('does not prepare a fifth queued frame until the renderer advances',async()=>{
 const s=setup(),original=s.fetchImpl
 let release,blocked=false
 const gate=new Promise(resolve=>{release=resolve})
 s.fetchImpl=async(path,options)=>{
  if(path==='/api/video-jobs/job'){
   if(s.seeks.length===4){
    if(!blocked){blocked=true;return {ok:true,json:async()=>({status:'rendering',completed_frames:0})}}
    await gate;return {ok:true,json:async()=>({status:'rendering',completed_frames:4})}
   }
   if(s.seeks.length<5)return {ok:true,json:async()=>({status:'rendering',completed_frames:0})}
  }
  return original(path,options)
 }
 const done=renderDedicatedVideo(s.a,{fetchImpl:s.fetchImpl,range:{start:0,count:5},streaming:true})
 await vi.waitFor(()=>expect(blocked).toBe(true))
 expect(s.seeks).toHaveLength(4)
 release();await done
 expect(s.seeks).toHaveLength(5)
})
