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

it('counts honeycomb half-planes again after a 30° rotation',()=>{
 const axes=Array.from({length:16},(_,i)=>{const r=Math.floor(i/4),c=i%4;return {start:[c*Math.sqrt(3)*1.125,-(3*r+(r+c)%2)*1.125,0]}})
 const catalog=['host','stem'].map(cluster_id=>({cluster_id,depth_step:.5,lattice_type:'HONEYCOMB',
 faces:[{id:'hc-0',normal:[0,1,0]}],display_frame:{axes,row:[0,-1,0],axis:[0,0,1]}}))
 const first={cluster_id:'host',face_id:'hc-0'},second={cluster_id:'stem'}
 expect(joinDepthLimit(catalog,first,second,0,180)).toBe(2)
 // A rotated finite rectangle has seven distinct planes, including a middle
 // plane retained for short connections. The limit is a bound, not a solve.
 expect(joinDepthLimit(catalog,first,second,0,30)).toBe(1.5)
 expect(joinDepthLimit(catalog,first,second,0,90)).toBe(1)
})

it('retains field-specific help inside a section with its own guidance',async()=>{
 const {updateJoinHelp}=await import('./join_solve_display.js')
 const panel=document.createElement('div')
 panel.innerHTML='<fieldset><div><input></div><p class="tool-help">Half-layer depth</p></fieldset><p class="tool-help">Select clusters</p><p data-join-status></p>'
 updateJoinHelp(panel,{arrangementSearch:{},status:'Ready'})
 expect(panel.querySelector('fieldset').title).toBe('Select clusters')
 expect(panel.querySelector('input').title).toBe('Half-layer depth')
})

it('bounds phase depth from occupied extents including empty internal layers and registered width',async()=>{
  const {phaseDepthLimit}=await import('./join_solve_display.js')
  const frame=(rows,cols)=>({row:[1,0,0],axis:[0,0,1],axes:[{start:[0,0,0]},{start:[(rows-1)*2.25,(cols-1)*2.25,0]}]})
  const catalog=[{cluster_id:'host',faces:[{id:'side',normal:[1,0,0]}],display_frame:frame(12,10)},
    {cluster_id:'stem',display_frame:frame(10,6)}]
  const bound=params=>phaseDepthLimit(catalog,{cluster_id:'host',face_id:'side'},{cluster_id:'stem'},params)
  expect(bound({autoRoll:true})).toBe(5)
  expect(bound({quarter_turns:1})).toBe(3)
  catalog[1].display_frame = frame(100,6)
  catalog[0].display_frame = frame(60,6)
  expect(bound({autoRoll:true})).toBe(50)
})

it('uses actual staggered planes and only compatible widths for automatic honeycomb limits', async()=>{
  const {phaseDepthLimit} = await import('./join_solve_display.js')
  const {phaseAngleRange} = await import('./join_angle.js')
  const beam = (cluster_id,rows,cols) => ({
    cluster_id, lattice_type:'HONEYCOMB', min_bp:0, max_bp:128,
    faces:[{id:'hc-6',normal:[0,1,0]}],
    display_frame:{axis:[0,0,1],row:[0,1,0],axes:Array.from({length:rows*cols},(_,i)=>{
      const r=Math.floor(i/cols),c=i%cols
      return {start:[c*Math.sqrt(3)*1.125,(3*r+(r+c)%2)*1.125,0]}
    })},
  })
  const catalog=[beam('host',4,12),beam('stem',4,12)]
  const first={cluster_id:'host',face_id:'hc-6'},second={cluster_id:'stem',face_id:'start'}
  expect(phaseDepthLimit(catalog,first,second,{autoRoll:true})).toBe(2)
  expect(phaseDepthLimit(catalog,first,second,{quarter_turns:1})).toBe(3)
  const range=attachment_bp=>phaseAngleRange(catalog,second,{corner_depth:1.5,attachment_bp,autoRoll:true},first)
  const [lo,hi]=range(64)
  expect(lo).toBeGreaterThan(5)
  expect(lo+hi).toBeCloseTo(180)
  expect(range(25)[0]).toBeGreaterThan(lo)
  expect(range(25)[0]+range(103)[1]).toBeCloseTo(180)
})
