// @vitest-environment jsdom
import {it,expect,vi} from 'vitest'
import {initVideoHistory,videoJobCard} from './video_history.js'
const job={id:'a'.repeat(32),name:'Camera',design_name:'Design',status:'completed',has_video:true,created_at:1,format:'mp4',width:1920,height:1080,duration:1,execution_target:'local'}
it('history offers playback and distinct hide/delete actions without rerendering the player',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
 HTMLMediaElement.prototype.pause=vi.fn();HTMLMediaElement.prototype.load=vi.fn()
 document.body.innerHTML='<button id="anchor" class="pxr-btn">Render</button>'
 const api=vi.fn(async()=>({directory:'/videos'})),refresh=vi.fn()
 const ui=initVideoHistory({anchor:document.getElementById('anchor'),api,refresh})
 try{
  ui.update([job]);await ui.open()
  document.querySelector('[data-play]').click()
  const video=document.querySelector('video');expect(video.controls).toBe(true)
  ui.update([{...job,name:'Renamed'}]);expect(document.querySelector('video')).toBe(video)
  document.querySelector('[data-delete]').click();expect(api).toHaveBeenCalledTimes(1)
  document.querySelector('[data-keep]').click();expect(api).toHaveBeenCalledTimes(1)
  document.querySelector('[data-hide]').click();await Promise.resolve();expect(api).toHaveBeenCalledWith(`/${job.id}/hide`,{method:'POST'})
  document.querySelector('[data-close]').click();expect(document.querySelector('video')).toBeNull()
 }finally{ui.dispose();document.body.innerHTML=''}
})
it('never offers cloud recovery for a failed browser render and escapes metadata',()=>{
 const html=videoJobCard({...job,status:'failed',source:'browser',name:'<script>'},{history:true})
 expect(html).not.toContain('data-local');expect(html).toContain('&lt;script&gt;')
})
it('encodes previews only on request and waits for new frames before enabling another',async()=>{
 document.body.innerHTML='<button id="anchor">Render</button>'
 let release
 const api=vi.fn(path=>path.endsWith('/preview')?new Promise(r=>{release=r}):Promise.resolve({directory:'/videos'}))
 const ui=initVideoHistory({anchor:document.getElementById('anchor'),api,refresh:vi.fn()})
 const active={...job,status:'rendering',source:'dedicated',preview_available_frames:2,preview_frames:0}
 try{
  ui.update([active]);await ui.open()
  expect(api).toHaveBeenCalledTimes(1)
  document.querySelector('[data-preview]').click()
  ui.update([active]);expect(document.querySelector('[data-preview]').disabled).toBe(true)
  release({preview_frames:2});await new Promise(r=>setTimeout(r,0))
  expect(document.querySelector('video').src).toContain('/preview?frames=2')
  expect(document.querySelector('[data-preview]').disabled).toBe(true)
  document.querySelector('[data-preview-play]').click()
  expect(api).toHaveBeenCalledTimes(2)
  ui.update([{...active,preview_available_frames:3}])
  expect(document.querySelector('[data-preview]').disabled).toBe(false)
 }finally{ui.dispose();document.body.innerHTML=''}
})

it('offers matching folder and partial download buttons for cancelled checkpoints',()=>{
 const html=videoJobCard({...job,status:'cancelled',source:'dedicated',completed_frames:10,preview_available_frames:10},{history:true})
 const root=document.createElement('div');root.innerHTML=html
 expect(root.querySelector('[data-folder]').className).toBe('btn')
 expect(root.querySelector('[data-download-preview]').className).toBe('btn')
 expect(root.querySelector('[data-download-preview]').disabled).toBe(false)
 root.innerHTML=videoJobCard({...job,status:'cancelled',source:'dedicated',preview_available_frames:0},{history:true})
 expect(root.querySelector('[data-download-preview]').disabled).toBe(true)
})

it('only marks disconnect safe after confirmed remote handoff',()=>{
 const cloud={...job,status:'rendering',durable_storage:{volume_id:'test'}}
 expect(videoJobCard(cloud)).toContain('Keep this computer awake')
 expect(videoJobCard({...cloud,remote_supervisor_ready:true})).toContain('this computer can disconnect')
})
