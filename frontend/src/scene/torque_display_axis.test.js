import {it,expect} from 'vitest'
import * as THREE from 'three'
import {torqueAxisFromFrame,torqueDisplayPose} from './torque_display_axis.js'
import {framesToUpdates} from '../ui/oxdna_display.js'
it('decodes the physical axis without treating its transport record as a nucleotide',()=>{
 const keys=[['helix',0,'FORWARD'],['__torque_axis__',0,0]]
 const frame=[1,2,3,1,0,0,0,0,1, 5,6,7,0,1,0,0,0,0]
 const axis=torqueAxisFromFrame(keys,frame)
 expect(axis).toEqual({position_nm:[5,6,7],direction:[0,1,0]})
 expect(framesToUpdates(keys,frame)).toHaveLength(1)
 const pose=torqueDisplayPose(axis)
 const direction=new THREE.Vector3(0,0,1).applyEuler(new THREE.Euler(...pose.rotation_deg.map(THREE.MathUtils.degToRad)))
 expect(direction.distanceTo(new THREE.Vector3(0,1,0))).toBeLessThan(1e-10)
 expect(torqueAxisFromFrame(keys,Array(18).fill(0))).toBeNull()
 expect(torqueAxisFromFrame([],[])).toBeNull()
})

import {transformTorquePose} from './torque_display_axis.js'
it('round trips a transverse pose through a rotated translated checkpoint frame',()=>{
 const frame={rotation:[[0,-1,0],[1,0,0],[0,0,1]],translation_nm:[20,30,40]}
 const canonical={kind:'pose',position_nm:[2,3,4],rotation_deg:[0,90,0]}
 const shown=transformTorquePose(canonical,frame)
 expect(shown.position_nm).toEqual([17,32,44])
 const a=new THREE.Vector3(0,0,1).applyEuler(new THREE.Euler(...shown.rotation_deg.map(THREE.MathUtils.degToRad)))
 expect(a.distanceTo(new THREE.Vector3(0,1,0))).toBeLessThan(1e-12)
 const restored=transformTorquePose(shown,frame,true)
 expect(restored.position_nm).toEqual(canonical.position_nm)
 const b=new THREE.Vector3(0,0,1).applyEuler(new THREE.Euler(...restored.rotation_deg.map(THREE.MathUtils.degToRad)))
 expect(b.distanceTo(new THREE.Vector3(1,0,0))).toBeLessThan(1e-12)
})
