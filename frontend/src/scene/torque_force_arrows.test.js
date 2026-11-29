// @vitest-environment jsdom
import {it,expect} from 'vitest'
import * as THREE from 'three'
import {initTorqueForceArrows,forceArrowLengths} from './torque_force_arrows.js'
import {torqueForcesFromFrame} from './torque_display_axis.js'
import {framesToUpdates} from '../ui/oxdna_display.js'
it('preserves relative magnitudes and excludes vectors from molecular updates',()=>{
 const keys=[['h',0,'FORWARD'],['__torque_force__',0,0],['__torque_force__',1,0]]
 const frame=[0,0,0,1,0,0, 1,2,3,0,3,4, 2,3,4,0,-6,-8]
 const vectors=torqueForcesFromFrame(keys,frame)
 expect(forceArrowLengths(vectors)).toEqual([3,6])
 expect(framesToUpdates(keys,frame)).toHaveLength(1)
})
it('updates direction/size with frames, hides zero loads and empty driven selections',()=>{
 const scene=new THREE.Scene();initTorqueForceArrows({scene})
 const emit=(name,detail)=>window.dispatchEvent(new CustomEvent(name,{detail}))
 emit('nadoc:torque-display',{jobId:'j',enabled:true,hasDrivenSites:true})
 emit('nadoc:torque-display-axis',{jobId:'j',forces:[{position_nm:[1,2,3],force_pn:[0,-2,0]}]})
 const group=scene.getObjectByName('torque-force-arrows'),arrow=group.children[0]
 expect(group.visible).toBe(true);expect(group.userData.arrow_count).toBe(1)
 expect(arrow.material.depthTest).toBe(false)
 emit('nadoc:simulation-engine',{engine:'namd'});expect(group.visible).toBe(false)
 emit('nadoc:simulation-engine',{engine:'oxdna'});expect(group.visible).toBe(true)
 const m=new THREE.Matrix4();arrow.getMatrixAt(0,m)
 expect(new THREE.Vector3(0,1,0).transformDirection(m).y).toBeCloseTo(-1)
 emit('nadoc:torque-display-axis',{jobId:'j',forces:[{position_nm:[1,2,3],force_pn:[0,0,0]}]})
 expect(arrow.count).toBe(0)
 emit('nadoc:torque-display',{jobId:'j',enabled:true,hasDrivenSites:false});expect(group.visible).toBe(false)
})
it('shows setup arrows, follows axis visibility, and preserves zero-force trajectory frames',()=>{
 const scene=new THREE.Scene()
 initTorqueForceArrows({scene,designRenderer:{getBackboneEntries:()=>[{pos:new THREE.Vector3(2,0,0),nuc:{strand_id:'s'}}]}})
 const emit=(name,detail)=>window.dispatchEvent(new CustomEvent(name,{detail}))
 const preview={visible:true,pose:{position_nm:[0,0,0],rotation_deg:[0,0,0]},settings:{mode:'tangential',drive:[{kind:'strand',id:'s'}],protocol_draft:{version:1,enabled:true,channel:'torque',segments:[{kind:'hold',value:10,steps:1000}]}}}
 emit('nadoc:torque-display',{jobId:'setup',enabled:true,hasDrivenSites:true})
 emit('nadoc:torque-setup-preview',preview)
 const group=scene.getObjectByName('torque-force-arrows')
 expect(group.visible).toBe(true);expect(group.userData.arrow_count).toBe(1)
 expect(group.userData.source).toBe('setup-direction-preview')
 emit('nadoc:torque-setup-preview',{...preview,visible:false});expect(group.visible).toBe(false)
 emit('nadoc:torque-setup-preview',preview)
 emit('nadoc:torque-display-axis',{jobId:'setup',value:{},forces:[{position_nm:[2,0,0],force_pn:[0,0,0]}]})
 expect(group.userData.source).toBe('trajectory');expect(group.userData.arrow_count).toBe(0)
 emit('nadoc:torque-display-axis',{jobId:null,value:null,forces:[]})
 expect(group.userData.arrow_count).toBe(1)
})
