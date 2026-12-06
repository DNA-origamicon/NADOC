import {expect,it} from 'vitest'
import {joinDepthLimit} from './join_solve_display.js'
it.each([[4,2],[6,3],[8,4],[80,32]])('bounds depth by half the selected end thickness (%i)', (n,expected)=>{
 const axes=Array.from({length:n*n},(_,i)=>({start:[Math.floor(i/n)*2.25,i%n*2.25,0]}))
 const catalog=['host','stem'].map(cluster_id=>({cluster_id,faces:[{id:'side',normal:[1,0,0]}],display_frame:{axes,row:[1,0,0],axis:[0,0,1]}}))
 expect(joinDepthLimit(catalog,{cluster_id:'host',face_id:'side'},{cluster_id:'stem'},0)).toBe(expected)
})

it('moves guidance to tooltips and reports real pending/ready stages',async()=>{
 const {updateJoinHelp}=await import('./join_solve_display.js')
 const panel=document.createElement('div')
 panel.innerHTML='<div><input></div><p class="tool-help">Guidance</p><p data-join-status></p><p data-join-report></p>'
 updateJoinHelp(panel,{previewLoading:true,arrangementSearch:{ready:true},status:'Checking routing'})
 expect(panel.querySelector('input').title).toBe('Guidance')
 expect(panel.querySelector('.tool-help').hidden).toBe(true)
 expect(panel.querySelector('progress').hasAttribute('value')).toBe(false)
 expect(panel.querySelector('[data-join-progress] label').textContent).toContain('Arrangements ✓')
 updateJoinHelp(panel,{preview:{valid:true},arrangementSearch:{ready:true},status:'Ready'})
 expect(panel.querySelector('progress').value).toBe(3)
 expect(panel.querySelector('[data-join-progress] label').textContent).toBe('Solution ready')
})

it('recomputes a rectangular end limit after a quarter-turn',()=>{
 const axes=(rows,cols)=>Array.from({length:rows*cols},(_,i)=>({start:[Math.floor(i/cols)*2.25,i%cols*2.25,0]}))
 const frame=axes=>({axes,row:[1,0,0],axis:[0,0,1]})
 const catalog=[{cluster_id:'host',faces:[{id:'side',normal:[1,0,0]}],display_frame:frame(axes(6,6))},
 {cluster_id:'stem',faces:[],display_frame:frame(axes(6,4))}]
 const first={cluster_id:'host',face_id:'side'},second={cluster_id:'stem'}
 expect(joinDepthLimit(catalog,first,second,0)).toBe(3)
 expect(joinDepthLimit(catalog,first,second,1)).toBe(2)
})
