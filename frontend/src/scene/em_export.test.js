import {expect,it,vi} from 'vitest'
import * as THREE from 'three'
import {createEMFieldOverlay} from './em_field.js'
import {registerEMExport,settleEMExport,prepareEMExportSize,hasVisibleEM,registerEMCloud,captureEMCloud} from './em_export.js'
it('awaits every active optical provider, propagates failures and unregisters independently',async()=>{
 const scene={}, other={}, order=[];let release
 const stop=registerEMExport(scene,async()=>{await new Promise(r=>{release=r});order.push('ready')})
 const fail=registerEMExport(scene,()=>{throw new Error('missing frame')})
 const pending=settleEMExport(scene)
 expect(order).toEqual([])
 await settleEMExport(other)
 release();await expect(pending).rejects.toThrow('missing frame')
 expect(order).toEqual(['ready']);stop();fail()
 await expect(settleEMExport(scene)).resolves.toBeUndefined()
})
it('scales EM points only, including both crossfade clouds, and restores sizes',()=>{
 const scene=new THREE.Scene()
 const fields=[3,7].map(size=>new THREE.Points(new THREE.BufferGeometry(),new THREE.PointsMaterial({size})))
 for(const p of fields){p.userData.emSamples=true;scene.add(p)}
 const other=new THREE.Points();scene.add(other)
 const restore=prepareEMExportSize(scene,4)
 expect(fields.map(p=>p.material.size)).toEqual([12,28]);expect(other.material.size).toBe(1)
 restore();expect(fields.map(p=>p.material.size)).toEqual([3,7])
})

it('requests an EM palette only for populated visible fields',()=>{
 const scene=new THREE.Scene(),root=new THREE.Group(),points=new THREE.Points()
 root.add(points);scene.add(root);points.userData.emSamples=true
 expect(hasVisibleEM(scene)).toBe(false)
 points.geometry.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0],3))
 expect(hasVisibleEM(scene)).toBe(true)
 root.visible=false;expect(hasVisibleEM(scene)).toBe(false)
})

it('refreshes export palettes for Smooth EM and respects crossfade visibility',()=>{
 const scene=new THREE.Scene(),overlay=createEMFieldOverlay(scene)
 const data={sampling:{layout:'octree'},sample_positions_nm:[[1,0,0],[0,1,0],[0,0,1],[0,0,0]],display_tetrahedra:[[0,1,2,3]],intensity:[100,4,4,4],outside:[1,1,1,1],cell_sizes_nm:Array(4).fill([1,1,1]),shape:[4,1,1],lower_nm:[0,0,0],upper_nm:[1,1,1],origin_nm:[0,0,0],basis:[[1,0,0],[0,1,0],[0,0,1]]}
 try{
  overlay.show(data,{mode:'smooth',minimum:3});expect(hasVisibleEM(scene)).toBe(true)
  overlay.weight(0);expect(hasVisibleEM(scene)).toBe(false)
  overlay.showTransition(data,{...data},.5,{mode:'smooth',minimum:3});expect(hasVisibleEM(scene)).toBe(true)
  scene.children[0].visible=false;expect(hasVisibleEM(scene)).toBe(false)
  overlay.clear();expect(hasVisibleEM(scene)).toBe(false)
 }finally{overlay.dispose()}
})

it('captures settled portable EM and refuses to silently omit an unregistered field',async()=>{
 const scene=new THREE.Scene(),points=new THREE.Points();points.userData.emSamples=true
 points.geometry.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0],3));scene.add(points)
 await expect(captureEMCloud(scene)).rejects.toThrow('portable simulation dependency')
 let ready=false
 const stopSettle=registerEMExport(scene,async()=>{ready=true})
 const stop=registerEMCloud(scene,()=>{expect(ready).toBe(true);return {em:{wavelength_nm:520},overlay:{mode:'smooth'}}})
 expect(await captureEMCloud(scene)).toEqual({em:{wavelength_nm:520},overlay:{mode:'smooth'}})
 const second=registerEMCloud(scene,()=>({em:{}}))
 await expect(captureEMCloud(scene)).rejects.toThrow('portable simulation dependency')
 second();stop();stopSettle();scene.remove(points)
 expect(await captureEMCloud(scene)).toEqual({em:null,overlay:{}})
})
