import {it,expect} from 'vitest'
import * as THREE from 'three'
import {setupLoadSign,setupForceVectors} from './torque_setup_forces.js'
const settings={mode:'tangential',drive:[{kind:'strand',id:'s'}],protocol_draft:{version:1,enabled:true,channel:'torque',segments:[{kind:'hold',value:0,steps:1000},{kind:'ramp',from:0,to:-30,steps:1000}]}}
it('skips baseline holds, respects sign and ignores inactive or all-zero protocols',()=>{
 expect(setupLoadSign(settings)).toBe(-1)
 expect(setupLoadSign({...settings,protocol_draft:{...settings.protocol_draft,enabled:false}})).toBe(0)
 expect(setupLoadSign({...settings,protocol_draft:{...settings.protocol_draft,segments:[{kind:'hold',value:0,steps:1000}]}})).toBe(0)
})
it('uses current sites and displayed axis with radius-weighted tangents, never radial vectors',()=>{
 const entries=[1,2].map(x=>({pos:new THREE.Vector3(x+10,0,0),nuc:{strand_id:'s'}}))
 const pose={position_nm:[10,0,0],rotation_deg:[0,0,0]}
 expect(setupForceVectors(settings,pose,entries,{}).map(v=>v.force_pn.map(x=>x || 0))).toEqual([[0,-1,0],[0,-2,0]])
 const rotated=setupForceVectors(settings,{...pose,rotation_deg:[90,0,0]},entries,{})
 expect(rotated[0].force_pn[2]).toBeCloseTo(-1)
 expect(setupForceVectors({...settings,drive:[]},pose,entries,{})).toEqual([])
})

it('rotation previews follow the tangential restoring force for holds and the beginning of ramps',()=>{
 const rotation={...settings,mode:'rotation',protocol_draft:{...settings.protocol_draft,channel:'rotation',segments:[{kind:'hold',value:270,steps:1000}]}}
 expect(setupLoadSign(rotation)).toBe(-1)
 expect(setupLoadSign({...rotation,protocol_draft:{...rotation.protocol_draft,segments:[{kind:'ramp',from:0,to:270,steps:1000}]}})).toBe(1)
})
