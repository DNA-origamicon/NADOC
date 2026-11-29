import {it,expect} from 'vitest'
import {torqueSelectionCenter,displayedSelectionEntries} from './torque_selection_center.js'

it.each(['FORWARD','REVERSE'])('centers domains and clusters on displayed helical axes (%s)',direction=>{
 const sign=direction==='FORWARD'?1:-1
 const geometry=[0,4].map(z=>({helix_id:'h',bp_index:z,direction,strand_id:'s',domain_index:0,
  backbone_position:[2,0,z],base_normal:[1,0,0],axis_tangent:[0,0,1],helical_site:{axis_point:[0,0,z]}}))
 // Rz(90°), translation (10,20,30); physical CM and backbone sites are distinct.
 const positions=geometry.map(n=>({...n,backbone_position:[10,23,30+n.bp_index],cm_position:[10,22,30+n.bp_index],helical_axis_position:[10,20,30+n.bp_index],nx:0,ny:1,nz:0,tx:0,ty:0,tz:sign}))
 const state={selection:{items:[{kind:'domain',strandId:'s',domainIndex:0}]},currentGeometry:geometry,currentDesign:{}}
 const before=JSON.stringify(geometry)
 expect(torqueSelectionCenter(state,{displayPositions:positions})).toEqual([10,20,32])
 state.selection.items=[{kind:'strand',id:'s'}]
 expect(torqueSelectionCenter(state,{displayPositions:positions})).toEqual([10,20,32])
 expect(JSON.stringify(geometry)).toBe(before)
 expect(displayedSelectionEntries(geometry,[])).toEqual([])
 expect(torqueSelectionCenter(state)).toEqual([0,0,2])
})
