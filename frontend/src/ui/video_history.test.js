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
